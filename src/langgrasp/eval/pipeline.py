"""Benchmark of the full pipeline: from a typed command to a lifted object.

Every failure is traced to one stage. The episode is repeated with more and more stages replaced by
ground truth, and the first replacement that makes it succeed shows what went wrong.
"""

import copy
from collections import Counter
from collections.abc import Iterator
from concurrent.futures import Future, ProcessPoolExecutor
from dataclasses import asdict, dataclass
from enum import StrEnum
from typing import Any

import numpy as np

from langgrasp.config import GraspConfig, ModelConfig, PerceptionConfig, SceneConfig
from langgrasp.eval.grasping import oracle_grasps
from langgrasp.eval.metrics import wilson_interval
from langgrasp.eval.perception import mask_iou, match_object
from langgrasp.grasp.controller import GraspController, Outcome
from langgrasp.language.command import parse_command
from langgrasp.language.reasoning import Reasoner
from langgrasp.perception.base import Mask, TextSegmenter
from langgrasp.pipeline import grasps_from_camera
from langgrasp.sim.camera import observe, workspace_region
from langgrasp.sim.scene import build_scene

TEMPLATES = ("pick up the {}", "grab the {}", "hand me the {}, please", "could you get the {}?")


# "indirect" uses the names from the language model, "indirect_rules" the same commands without it.
KINDS = ("category", "description", "indirect", "indirect_rules")


class Result(StrEnum):
    SUCCESS = "success"
    NOT_FOUND = "not_found"  # the detector was not confident enough
    WRONG_OBJECT = "wrong_object"  # the mask covers another object or the background
    MASK = "mask"  # succeeds with the true mask
    GEOMETRY = "geometry"  # succeeds with the true object surface
    GRASP = "grasp"  # fails even with ground truth


@dataclass(frozen=True)
class Task:
    command: str
    kind: str  # one of KINDS
    target: str
    prompts: tuple[str, ...]  # alternative names for the detector


@dataclass(frozen=True)
class Episode:
    seed: int
    command: str
    kind: str
    target: str
    prompts: tuple[str, ...]
    result: Result
    outcome: Outcome | None = None  # of the grasp, None if it was not attempted
    selected: str | None = None
    score: float | None = None
    iou: float | None = None


def name_requests(reasoner: Reasoner, config: SceneConfig) -> dict[str, list[str]]:
    """Object names for every indirect request of the object list."""
    requests = dict.fromkeys(request for obj in config.objects for request in obj.indirect)
    return {request: reasoner.name_objects(parse_command(request)) for request in requests}


def make_tasks(seed: int, config: SceneConfig, names: dict[str, list[str]]) -> list[Task]:
    """Commands for every object of a scene, with varying wording.

    names holds the answers of the language model. Requests without an answer are left out.
    """
    scene = build_scene(seed, config)
    rng = np.random.default_rng(seed)
    tasks = []
    for obj in scene.objects:
        for kind, phrase in (("category", obj.category), ("description", obj.description)):
            command = str(rng.choice(TEMPLATES)).format(phrase)
            tasks.append(Task(command, kind, obj.name, (parse_command(command),)))
    for obj in scene.objects:
        request = str(rng.choice(obj.indirect))
        if request in names:
            command = f"hand me {request}"
            tasks.append(Task(command, "indirect", obj.name, tuple(names[request])))
            tasks.append(Task(command, "indirect_rules", obj.name, (parse_command(command),)))
    return tasks


def run_pipeline(
    model: TextSegmenter,
    seeds: range,
    scene_config: SceneConfig,
    grasp_config: GraspConfig,
    names: dict[str, list[str]],
    workers: int = 2,
) -> Iterator[list[Episode]]:
    """Yield the episodes of each scene. Grasps run in worker processes next to the models."""
    with ProcessPoolExecutor(workers) as pool:
        pending: list[Future[list[Episode]]] = []
        for seed in seeds:
            tasks = make_tasks(seed, scene_config, names)
            scene = build_scene(seed, scene_config)
            segments = model.find_any(
                observe(scene)[0].rgb,
                [list(task.prompts) for task in tasks],
                workspace_region(scene),
            )
            found = [None if s is None else (s.mask, s.detection.score) for s in segments]
            pending.append(pool.submit(grasp_scene, seed, tasks, found, scene_config, grasp_config))
            while pending and (pending[0].done() or len(pending) > 2 * workers):
                yield pending.pop(0).result()
        for future in pending:
            yield future.result()


def grasp_scene(
    seed: int,
    tasks: list[Task],
    found: list[tuple[Mask, float] | None],
    scene_config: SceneConfig,
    grasp_config: GraspConfig,
) -> list[Episode]:
    """Execute the grasps for all commands of a scene, each from the same start state."""
    scene = build_scene(seed, scene_config)
    observation, truth = observe(scene)
    initial = copy.copy(scene.data)
    controller = GraspController(grasp_config)

    known: dict[tuple[str, Result, bytes], Outcome] = {}

    def attempt(target: str, stage: Result, mask: Mask) -> Outcome:
        """Grasp with ground truth for everything before the given stage."""
        # Different commands often give the same mask, and then the same deterministic grasp.
        key = (target, stage, mask.tobytes() if stage == Result.MASK else b"")
        if key not in known:
            known[key] = simulate(target, stage, mask)
        return known[key]

    def simulate(target: str, stage: Result, mask: Mask) -> Outcome:
        scene.data = copy.copy(initial)
        obj = scene.find(target)
        if stage == Result.GRASP:
            grasps = oracle_grasps(scene, obj, grasp_config)
        else:
            used = mask if stage == Result.MASK else truth[target]
            grasps = grasps_from_camera(observation, used, grasp_config)
        return controller.execute(scene, obj, grasps)

    episodes = []
    for task, segment in zip(tasks, found, strict=True):
        start = (seed, task.command, task.kind, task.target, task.prompts)
        if segment is None:
            episodes.append(Episode(*start, Result.NOT_FOUND))
            continue
        mask, score = segment
        selected = match_object(mask, truth)
        details: dict[str, Any] = {
            "selected": selected,
            "score": round(score, 4),
            "iou": round(mask_iou(mask, truth[task.target]), 4),
        }
        if selected != task.target:
            episodes.append(Episode(*start, Result.WRONG_OBJECT, **details))
            continue
        outcome = attempt(task.target, Result.MASK, mask)
        if outcome == Outcome.SUCCESS:
            result = Result.SUCCESS
        elif attempt(task.target, Result.GEOMETRY, mask) == Outcome.SUCCESS:
            result = Result.MASK
        elif attempt(task.target, Result.GRASP, mask) == Outcome.SUCCESS:
            result = Result.GEOMETRY
        else:
            result = Result.GRASP
        episodes.append(Episode(*start, result, outcome, **details))
    return episodes


def summarize(episodes: list[Episode]) -> dict[str, Any]:
    counts = Counter(str(e.result) for e in episodes)
    successes = counts[Result.SUCCESS]
    low, high = wilson_interval(successes, len(episodes))
    return {
        "episodes": len(episodes),
        "successes": successes,
        "success_rate": round(successes / len(episodes), 4),
        "ci95": [round(low, 4), round(high, 4)],
        "results": {str(r): counts[r] for r in Result if counts[r]},
    }


def to_json(
    episodes: list[Episode],
    seeds: range,
    scene_config: SceneConfig,
    grasp_config: GraspConfig,
    perception_config: PerceptionConfig,
    language_config: ModelConfig | None,
) -> dict[str, Any]:
    kinds = [kind for kind in KINDS if any(e.kind == kind for e in episodes)]
    return {
        "seeds": [seeds.start, seeds.stop - 1],
        "scene_config": scene_config.model_dump(mode="json"),
        "grasp_config": grasp_config.model_dump(mode="json"),
        "perception_config": perception_config.model_dump(mode="json"),
        "language_config": language_config.model_dump(mode="json") if language_config else None,
        "by_kind": {kind: summarize([e for e in episodes if e.kind == kind]) for kind in kinds},
        "episodes": [asdict(e) for e in episodes],
    }


def format_table(episodes: list[Episode]) -> str:
    """Markdown table: success and number of failures per stage."""
    failures = [r for r in Result if r != Result.SUCCESS]
    titles = " | ".join(str(r).replace("_", " ").capitalize() for r in failures)
    lines = [
        f"| Object | Command | Success | Rate | 95 % interval | {titles} |",
        "| --- " * (5 + len(failures)) + "|",
    ]
    groups = [
        (target, kind, [e for e in episodes if (e.target, e.kind) == (target, kind)])
        for target, kind in sorted({(e.target, e.kind) for e in episodes})
    ]
    for kind in sorted({e.kind for e in episodes}):
        groups.append(("**all**", kind, [e for e in episodes if e.kind == kind]))
    for target, kind, group in groups:
        row = summarize(group)
        low, high = row["ci95"]
        counts = " | ".join(str(row["results"].get(str(r), "-")) for r in failures)
        lines.append(
            f"| {target} | {kind} | {row['successes']}/{row['episodes']} "
            f"| {row['success_rate']:.1%} | {low:.1%} to {high:.1%} | {counts} |"
        )
    return "\n".join(lines)
