"""Oracle benchmark: grasping with ground-truth object geometry.

It leaves out perception, so its success rate is the upper bound for the full pipeline.
"""

import copy
import os
from collections import Counter
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from functools import partial
from typing import Any

import mujoco
import numpy as np

from langgrasp.config import GraspConfig, ObjectConfig, SceneConfig
from langgrasp.eval.metrics import wilson_interval
from langgrasp.grasp.controller import GraspController, Outcome
from langgrasp.grasp.planner import Grasp, plan_grasps
from langgrasp.sim.scene import Scene, build_scene


@dataclass(frozen=True)
class Episode:
    seed: int
    object: str
    category: str
    objects_in_scene: int
    outcome: Outcome


def oracle_grasps(scene: Scene, target: ObjectConfig, config: GraspConfig) -> list[Grasp]:
    others = [scene.object_points(obj) for obj in scene.objects if obj != target]
    obstacles = np.concatenate(others) if others else np.empty((0, 3))
    return plan_grasps(scene.object_points(target), obstacles, config)


def run_oracle_scene(seed: int, scene_config: SceneConfig, config: GraspConfig) -> list[Episode]:
    """One episode per object, each starting from the same settled scene."""
    scene = build_scene(seed, scene_config)
    controller = GraspController(config)
    initial = copy.copy(scene.data)
    episodes = []
    for target in scene.objects:
        scene.data = copy.copy(initial)
        outcome = controller.execute(scene, target, oracle_grasps(scene, target, config))
        episodes.append(Episode(seed, target.name, target.category, len(scene.objects), outcome))
    return episodes


def run_oracle(
    seeds: range, scene_config: SceneConfig, config: GraspConfig, workers: int | None = None
) -> Iterator[list[Episode]]:
    """Yield the episodes of each scene, in order of the seeds."""
    run = partial(run_oracle_scene, scene_config=scene_config, config=config)
    with ProcessPoolExecutor(workers or os.cpu_count()) as pool:
        yield from pool.map(run, seeds)


def summarize(episodes: list[Episode]) -> dict[str, Any]:
    successes = sum(e.outcome == Outcome.SUCCESS for e in episodes)
    low, high = wilson_interval(successes, len(episodes))
    return {
        "episodes": len(episodes),
        "successes": successes,
        "success_rate": round(successes / len(episodes), 4),
        "ci95": [round(low, 4), round(high, 4)],
        "outcomes": dict(Counter(str(e.outcome) for e in episodes)),
    }


def by_object(episodes: list[Episode]) -> dict[str, dict[str, Any]]:
    names = sorted({e.object for e in episodes})
    return {name: summarize([e for e in episodes if e.object == name]) for name in names}


def to_json(
    episodes: list[Episode], seeds: range, scene_config: SceneConfig, config: GraspConfig
) -> dict[str, Any]:
    return {
        "mujoco": mujoco.__version__,
        "seeds": [seeds.start, seeds.stop - 1],
        "scene_config": scene_config.model_dump(mode="json"),
        "grasp_config": config.model_dump(mode="json"),
        "overall": summarize(episodes),
        "by_object": by_object(episodes),
        "episodes": [asdict(e) for e in episodes],
    }


def format_table(episodes: list[Episode]) -> str:
    """Markdown table with one row per object."""
    lines = [
        "| Object | Success | Rate | 95 % interval | Failures |",
        "| --- | --- | --- | --- | --- |",
    ]
    rows = [*by_object(episodes).items(), ("**all**", summarize(episodes))]
    for name, row in rows:
        failures = {k: v for k, v in row["outcomes"].items() if k != Outcome.SUCCESS}
        low, high = row["ci95"]
        lines.append(
            f"| {name} | {row['successes']}/{row['episodes']} | {row['success_rate']:.1%} "
            f"| {low:.1%} to {high:.1%} "
            f"| {', '.join(f'{v} {k}' for k, v in sorted(failures.items())) or '-'} |"
        )
    return "\n".join(lines)
