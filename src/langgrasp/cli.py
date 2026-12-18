"""Command line interface."""

import json
from pathlib import Path
from typing import Annotated, NoReturn

import typer

from langgrasp import __version__
from langgrasp.config import DEFAULT_CONFIG_DIR, load_grasp_config, load_scene_config

app = typer.Typer(
    help="Language-guided robot grasping in simulation.",
    no_args_is_help=True,
    add_completion=False,
)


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


def _not_implemented(command: str) -> NoReturn:
    typer.echo(f"langgrasp {command}: not implemented yet", err=True)
    raise typer.Exit(code=1)


ConfigDir = Annotated[Path, typer.Option("--configs", help="Folder with the YAML files.")]


@app.command()
def scene(
    seed: Annotated[int, typer.Option(help="Scene number.")] = 0,
    out: Annotated[Path, typer.Option(help="Output folder.")] = Path("outputs/scene"),
    configs: ConfigDir = DEFAULT_CONFIG_DIR,
) -> None:
    """Generate a random tabletop scene and save its camera images."""
    from langgrasp.sim.camera import observe, save_images
    from langgrasp.sim.scene import build_scene

    generated = build_scene(seed, load_scene_config(configs / "scene.yaml"))
    observation, masks = observe(generated)
    save_images(observation, masks, out)
    for obj in generated.objects:
        x, y, _ = generated.object_pose(obj)[0]
        typer.echo(f"{obj.name:14} x={x:.3f} y={y:+.3f} visible_pixels={masks[obj.name].sum()}")
    typer.echo(f"images in {out}")


@app.command()
def perceive() -> None:
    """Find the object described by a text prompt in a rendered scene."""
    _not_implemented("perceive")


@app.command()
def run(
    target: Annotated[str, typer.Option("--object", help="Object name or category.")],
    seed: Annotated[int, typer.Option("--scene", help="Scene number.")] = 0,
    video: Annotated[Path | None, typer.Option(help="Save a video (needs the viz extra).")] = None,
    configs: ConfigDir = DEFAULT_CONFIG_DIR,
) -> None:
    """Grasp one object, using its ground-truth geometry."""
    from langgrasp.eval.oracle import oracle_grasps
    from langgrasp.grasp.controller import GraspController, Outcome
    from langgrasp.sim.scene import build_scene
    from langgrasp.sim.video import record

    grasp_config = load_grasp_config(configs / "grasp.yaml")
    generated = build_scene(seed, load_scene_config(configs / "scene.yaml"))
    try:
        obj = generated.find(target)
    except KeyError:
        names = ", ".join(o.name for o in generated.objects)
        raise typer.BadParameter(f"scene {seed} contains: {names}", param_hint="--object") from None
    grasps = oracle_grasps(generated, obj, grasp_config)
    controller = GraspController(grasp_config)
    if video is None:
        outcome = controller.execute(generated, obj, grasps)
    else:
        with record(generated, video) as on_step:
            outcome = controller.execute(generated, obj, grasps, on_step)
    typer.echo(f"{obj.name}: {outcome}")
    raise typer.Exit(code=0 if outcome == Outcome.SUCCESS else 1)


@app.command()
def benchmark(
    scenes: Annotated[int, typer.Option(min=1, help="Number of scenes.")] = 100,
    first_seed: Annotated[int, typer.Option(help="Number of the first scene.")] = 0,
    out: Annotated[Path, typer.Option(help="Result file.")] = Path("outputs/oracle.json"),
    workers: Annotated[int | None, typer.Option(help="Processes, default: all cores.")] = None,
    configs: ConfigDir = DEFAULT_CONFIG_DIR,
) -> None:
    """Grasp every object of many scenes with ground-truth geometry (oracle)."""
    from langgrasp.eval.oracle import format_table, run_oracle, to_json

    scene_config = load_scene_config(configs / "scene.yaml")
    grasp_config = load_grasp_config(configs / "grasp.yaml")
    seeds = range(first_seed, first_seed + scenes)
    episodes = []
    with typer.progressbar(
        run_oracle(seeds, scene_config, grasp_config, workers), length=scenes, label="scenes"
    ) as results:
        for scene_episodes in results:
            episodes += scene_episodes
    out.parent.mkdir(parents=True, exist_ok=True)
    result = to_json(episodes, seeds, scene_config, grasp_config)
    out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    typer.echo(format_table(episodes))
