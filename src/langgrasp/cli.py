"""Command line interface."""

import json
from contextlib import nullcontext
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any, Literal

import typer

from langgrasp import __version__
from langgrasp.config import (
    DEFAULT_CONFIG_DIR,
    GraspConfig,
    ObjectConfig,
    SceneConfig,
    load_grasp_config,
    load_language_config,
    load_perception_config,
    load_scene_config,
)

if TYPE_CHECKING:
    from langgrasp.grasp.planner import Grasp
    from langgrasp.language.reasoning import Reasoner
    from langgrasp.perception.base import TextSegmenter
    from langgrasp.sim.scene import Scene

app = typer.Typer(
    help="Language-guided robot grasping in simulation.",
    no_args_is_help=True,
    add_completion=False,
)
benchmark_app = typer.Typer(help="Evaluate parts of the pipeline over many scenes.")
app.add_typer(benchmark_app, name="benchmark", no_args_is_help=True)


def _print_version(value: bool) -> None:
    if value:
        typer.echo(f"langgrasp {__version__}")
        raise typer.Exit


@app.callback()
def main(
    version: Annotated[
        bool,
        typer.Option(
            "--version", callback=_print_version, is_eager=True, help="Show the version and exit."
        ),
    ] = False,
) -> None:
    pass


ConfigDir = Annotated[Path, typer.Option("--configs", help="Folder with the YAML files.")]


Scenes = Annotated[int, typer.Option(min=1, help="Number of scenes.")]
FirstSeed = Annotated[int, typer.Option(help="Number of the first scene.")]
ResultFile = Annotated[Path, typer.Option(help="Result file.")]
Workers = Annotated[int | None, typer.Option(help="Processes, default: all cores.")]
PerceptionFile = Annotated[
    Path | None, typer.Option("--perception", help="Perception YAML, default: perception.yaml.")
]

SceneFile = Annotated[
    Path | None, typer.Option("--scene-config", help="Scene YAML, default: scene.yaml.")
]


def _load_text_segmenter(config: Path) -> "TextSegmenter":
    try:
        from langgrasp.perception.models import load_text_segmenter
    except ImportError as error:
        raise typer.BadParameter("run first: uv sync --extra perception") from error
    return load_text_segmenter(load_perception_config(config))


def _load_reasoner(configs: Path) -> "Reasoner":
    try:
        from langgrasp.language.models import load_reasoner
    except ImportError as error:
        raise typer.BadParameter("run first: uv sync --extra perception") from error
    return load_reasoner(load_language_config(configs / "language.yaml"))


@app.command()
def scene(
    seed: Annotated[int, typer.Option(help="Scene number.")] = 0,
    out: Annotated[Path, typer.Option(help="Output folder.")] = Path("outputs/scene"),
    scene_file: SceneFile = None,
    configs: ConfigDir = DEFAULT_CONFIG_DIR,
) -> None:
    """Generate a random tabletop scene and save its camera images."""
    from langgrasp.sim.camera import observe, save_images
    from langgrasp.sim.scene import build_scene

    generated = build_scene(seed, load_scene_config(scene_file or configs / "scene.yaml"))
    observation, masks = observe(generated)
    save_images(observation, masks, out)
    for obj in generated.objects:
        x, y, _ = generated.object_pose(obj)[0]
        typer.echo(f"{obj.name:14} x={x:.3f} y={y:+.3f} visible_pixels={masks[obj.name].sum()}")
    typer.echo(f"images in {out}")


@app.command()
def perceive(
    prompt: Annotated[str, typer.Option(help="What to look for, for example 'green mug'.")],
    seed: Annotated[int, typer.Option("--scene", help="Scene number.")] = 0,
    out: Annotated[Path, typer.Option(help="Image to write.")] = Path("outputs/perceive.png"),
    perception: PerceptionFile = None,
    scene_file: SceneFile = None,
    configs: ConfigDir = DEFAULT_CONFIG_DIR,
) -> None:
    """Find the object described by a text prompt in a rendered scene."""
    from langgrasp.perception.draw import save_overlay
    from langgrasp.sim.camera import observe, workspace_region
    from langgrasp.sim.scene import build_scene

    model = _load_text_segmenter(perception or configs / "perception.yaml")
    generated = build_scene(seed, load_scene_config(scene_file or configs / "scene.yaml"))
    observation, _ = observe(generated)
    segment = model.find(observation.rgb, [prompt], workspace_region(generated))[0]
    if segment is None:
        typer.echo(f"no {prompt!r} found")
        raise typer.Exit(code=1)
    save_overlay(observation.rgb, segment, prompt, out)
    typer.echo(f"score {segment.detection.score:.2f}, {segment.mask.sum()} pixels, image in {out}")


@app.command()
def run(
    command: Annotated[
        str | None, typer.Option(help="What to do, for example 'pick up the mug'.")
    ] = None,
    target: Annotated[
        str | None,
        typer.Option("--object", help="Instead of a command: grasp this object with ground truth."),
    ] = None,
    seed: Annotated[int, typer.Option("--scene", help="Scene number.")] = 0,
    reason: Annotated[
        bool | None,
        typer.Option(
            help="Ask the language model what the command could mean. Default: only for commands "
            "like 'hand me something to drink from'."
        ),
    ] = None,
    video: Annotated[Path | None, typer.Option(help="Save a video (needs the viz extra).")] = None,
    overlay: Annotated[Path | None, typer.Option(help="Save the detected mask as image.")] = None,
    perception: PerceptionFile = None,
    scene_file: SceneFile = None,
    configs: ConfigDir = DEFAULT_CONFIG_DIR,
) -> None:
    """Pick up the object described by a command."""
    from langgrasp.eval.grasping import oracle_grasps
    from langgrasp.grasp.controller import GraspController, Outcome
    from langgrasp.sim.scene import build_scene
    from langgrasp.sim.video import record

    if (command is None) == (target is None):
        raise typer.BadParameter("give either --command or --object")
    grasp_config = load_grasp_config(configs / "grasp.yaml")
    generated = build_scene(seed, load_scene_config(scene_file or configs / "scene.yaml"))
    if command is not None:
        prompts = _object_names(command, reason, configs)
        model = _load_text_segmenter(perception or configs / "perception.yaml")
        obj, grasps = _perceive_and_plan(model, generated, prompts, grasp_config, overlay)
    else:
        try:
            obj = generated.find(str(target))
        except KeyError:
            names = ", ".join(o.name for o in generated.objects)
            message = f"scene {seed} contains: {names}"
            raise typer.BadParameter(message, param_hint="--object") from None
        grasps = oracle_grasps(generated, obj, grasp_config)

    controller = GraspController(grasp_config)
    with record(generated, video) if video else nullcontext() as on_step:
        outcome = controller.execute(generated, obj, grasps, on_step)
    typer.echo(f"{obj.name}: {outcome}")
    raise typer.Exit(code=0 if outcome == Outcome.SUCCESS else 1)


def _object_names(command: str, reason: bool | None, configs: Path) -> list[str]:
    from langgrasp.language.command import names_no_object, parse_command

    request = parse_command(command)
    if not (names_no_object(request) if reason is None else reason):
        return [request]
    names = _load_reasoner(configs).name_objects(request)
    typer.echo(f"{request!r} could be: {', '.join(names) or 'nothing'}")
    return names


def _perceive_and_plan(
    model: "TextSegmenter",
    scene: "Scene",
    prompts: list[str],
    grasp_config: GraspConfig,
    overlay: Path | None,
) -> "tuple[ObjectConfig, list[Grasp]]":
    from langgrasp.eval.perception import match_object
    from langgrasp.perception.draw import save_overlay
    from langgrasp.pipeline import grasps_from_camera
    from langgrasp.sim.camera import observe, workspace_region

    prompt = " / ".join(prompts)
    observation, truth = observe(scene)
    segment = model.find_any(observation.rgb, [prompts], workspace_region(scene))[0]
    if segment is None:
        typer.echo(f"no {prompt!r} found")
        raise typer.Exit(code=1)
    if overlay:
        save_overlay(observation.rgb, segment, prompt, overlay)
    # Ground truth is used only here, to know which object has to be lifted for a success.
    selected = match_object(segment.mask, truth)
    if selected is None:
        typer.echo(f"{prompt!r} was located on the background")
        raise typer.Exit(code=1)
    typer.echo(f"{prompt!r} -> {selected} (score {segment.detection.score:.2f})")
    return scene.find(selected), grasps_from_camera(observation, segment.mask, grasp_config)


@benchmark_app.command("oracle")
def benchmark_oracle(
    scenes: Scenes = 100,
    first_seed: FirstSeed = 0,
    out: ResultFile = Path("outputs/oracle.json"),
    workers: Workers = None,
    scene_file: SceneFile = None,
    configs: ConfigDir = DEFAULT_CONFIG_DIR,
) -> None:
    """Grasp every object of many scenes with ground-truth geometry."""
    scene_config = load_scene_config(scene_file or configs / "scene.yaml")
    _grasping("truth", range(first_seed, first_seed + scenes), scene_config, out, workers, configs)


@benchmark_app.command("geometry")
def benchmark_geometry(
    scenes: Scenes = 100,
    first_seed: FirstSeed = 0,
    out: ResultFile = Path("outputs/geometry.json"),
    noise: Annotated[
        float | None, typer.Option(min=0, help="Depth noise at 1 m, default: from scene.yaml.")
    ] = None,
    workers: Workers = None,
    scene_file: SceneFile = None,
    configs: ConfigDir = DEFAULT_CONFIG_DIR,
) -> None:
    """Estimate poses and grasp from the depth image, with true object masks."""
    scene_config = load_scene_config(scene_file or configs / "scene.yaml")
    if noise is not None:
        camera = scene_config.camera.model_copy(update={"depth_noise": noise})
        scene_config = scene_config.model_copy(update={"camera": camera})
    _grasping("depth", range(first_seed, first_seed + scenes), scene_config, out, workers, configs)


def _grasping(
    source: Literal["truth", "depth"],
    seeds: range,
    scene_config: SceneConfig,
    out: Path,
    workers: int | None,
    configs: Path,
) -> None:
    from langgrasp.eval.grasping import format_error_table, format_table, run_grasping, to_json

    grasp_config = load_grasp_config(configs / "grasp.yaml")
    episodes = []
    with typer.progressbar(
        run_grasping(seeds, scene_config, grasp_config, source, workers),
        length=len(seeds),
        label="scenes",
    ) as results:
        for scene_episodes in results:
            episodes += scene_episodes
    _write_json(to_json(episodes, seeds, scene_config, grasp_config), out)
    typer.echo(format_table(episodes))
    if source == "depth":
        typer.echo("\n" + format_error_table(episodes))


@benchmark_app.command("perception")
def benchmark_perception(
    scenes: Scenes = 100,
    first_seed: FirstSeed = 0,
    absent: Annotated[
        int | None, typer.Option(help="Prompts for missing objects per scene, default: all.")
    ] = None,
    out: ResultFile = Path("outputs/perception.json"),
    perception: PerceptionFile = None,
    scene_file: SceneFile = None,
    configs: ConfigDir = DEFAULT_CONFIG_DIR,
) -> None:
    """Compare predicted masks with the true masks for every object of many scenes."""
    from langgrasp.eval.perception import format_table, measure_latency, run_perception, to_json

    path = perception or configs / "perception.yaml"
    config = load_perception_config(path)
    scene_config = load_scene_config(scene_file or configs / "scene.yaml")
    model = _load_text_segmenter(path)
    seeds = range(first_seed, first_seed + scenes)
    queries = []
    with typer.progressbar(
        run_perception(model, seeds, scene_config, absent), length=scenes, label="scenes"
    ) as results:
        for scene_queries in results:
            queries += scene_queries
    latency = measure_latency(model, seeds, scene_config)
    _write_json(to_json(queries, seeds, config, latency), out)
    typer.echo(format_table(queries, config.detector.threshold))
    typer.echo(f"one prompt: {latency}")


@benchmark_app.command("pipeline")
def benchmark_pipeline(
    scenes: Scenes = 100,
    first_seed: FirstSeed = 0,
    out: ResultFile = Path("outputs/pipeline.json"),
    workers: Annotated[int, typer.Option(min=1, help="Processes for the grasps.")] = 2,
    indirect: Annotated[
        bool, typer.Option(help="Include requests such as 'something to drink from'.")
    ] = True,
    perception: PerceptionFile = None,
    scene_file: SceneFile = None,
    configs: ConfigDir = DEFAULT_CONFIG_DIR,
) -> None:
    """Run the full pipeline with several commands per object and trace every failure."""
    from langgrasp.eval.pipeline import format_table, name_requests, run_pipeline, to_json

    path = perception or configs / "perception.yaml"
    perception_config = load_perception_config(path)
    scene_config = load_scene_config(scene_file or configs / "scene.yaml")
    grasp_config = load_grasp_config(configs / "grasp.yaml")
    language_config = load_language_config(configs / "language.yaml") if indirect else None
    # The language model is freed before the vision models are loaded, to save memory.
    names = name_requests(_load_reasoner(configs), scene_config) if indirect else {}
    model = _load_text_segmenter(path)
    seeds = range(first_seed, first_seed + scenes)
    episodes = []
    with typer.progressbar(
        run_pipeline(model, seeds, scene_config, grasp_config, names, workers),
        length=scenes,
        label="scenes",
    ) as results:
        for scene_episodes in results:
            episodes += scene_episodes
            # Saved after every scene, so that an interrupted run is not lost.
            result = to_json(
                episodes, seeds, scene_config, grasp_config, perception_config, language_config
            )
            _write_json(result, out)
    typer.echo(format_table(episodes))


def _write_json(result: dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
