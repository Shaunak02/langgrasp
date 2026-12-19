"""Grasping benchmarks that leave out the vision models.

truth: the planner gets the true object surfaces. Upper bound for everything else.
depth: the planner gets the depth image and the true mask. Isolates the errors of 3D estimation.
"""

import copy
import os
from collections import Counter
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from functools import partial
from typing import Any, Literal

import mujoco
import numpy as np

from langgrasp.config import GraspConfig, ObjectConfig, SceneConfig
from langgrasp.eval.metrics import wilson_interval
from langgrasp.geometry.cloud import Points, object_cloud
from langgrasp.geometry.pose import estimate_pose, yaw_error
from langgrasp.grasp.controller import GraspController, Outcome
from langgrasp.grasp.planner import Grasp, plan_grasps
from langgrasp.pipeline import grasps_from_camera
from langgrasp.sim.camera import observe
from langgrasp.sim.scene import Scene, build_scene

Source = Literal["truth", "depth"]


@dataclass(frozen=True)
class Episode:
    seed: int
    object: str
    category: str
    objects_in_scene: int
    outcome: Outcome
    position_error_mm: float | None = None
    yaw_error_deg: float | None = None  # only for elongated objects
    height_error_mm: float | None = None


def oracle_grasps(scene: Scene, target: ObjectConfig, config: GraspConfig) -> list[Grasp]:
    others = [scene.object_points(obj) for obj in scene.objects if obj != target]
    obstacles = np.concatenate(others) if others else np.empty((0, 3))
    return plan_grasps(scene.object_points(target), obstacles, config)


def run_scene(
    seed: int, scene_config: SceneConfig, config: GraspConfig, source: Source
) -> list[Episode]:
    """One episode per object, each starting from the same settled scene."""
    scene = build_scene(seed, scene_config)
    controller = GraspController(config)
    initial = copy.copy(scene.data)
    observation, masks = observe(scene) if source == "depth" else (None, {})
    episodes = []
    for target in scene.objects:
        scene.data = copy.copy(initial)
        errors: dict[str, float | None] = {}
        if observation is None:
            grasps = oracle_grasps(scene, target, config)
        else:
            mask = masks[target.name]
            errors = pose_errors(object_cloud(observation, mask), scene.object_points(target))
            grasps = grasps_from_camera(observation, mask, config)
        outcome = controller.execute(scene, target, grasps)
        episodes.append(
            Episode(seed, target.name, target.category, len(scene.objects), outcome, **errors)
        )
    return episodes


def pose_errors(estimated: Points, truth: Points) -> dict[str, float | None]:
    """Compare both clouds with the same pose estimator."""
    if not len(estimated):
        return {}
    pose, true_pose = estimate_pose(estimated), estimate_pose(truth)
    yaw = float(np.degrees(yaw_error(pose.yaw, true_pose.yaw)))
    return {
        "position_error_mm": round(1000 * float(np.linalg.norm(pose.centre - true_pose.centre)), 2),
        "yaw_error_deg": round(yaw, 2) if true_pose.elongated else None,
        "height_error_mm": round(1000 * abs(pose.height - true_pose.height), 2),
    }


def run_grasping(
    seeds: range,
    scene_config: SceneConfig,
    config: GraspConfig,
    source: Source,
    workers: int | None = None,
) -> Iterator[list[Episode]]:
    """Yield the episodes of each scene, in order of the seeds."""
    run = partial(run_scene, scene_config=scene_config, config=config, source=source)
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
        "position_error_mm": _median_p95([e.position_error_mm for e in episodes]),
        "yaw_error_deg": _median_p95([e.yaw_error_deg for e in episodes]),
        "height_error_mm": _median_p95([e.height_error_mm for e in episodes]),
    }


def _median_p95(values: list[float | None]) -> list[float] | None:
    known = [v for v in values if v is not None]
    return [round(float(np.percentile(known, p)), 1) for p in (50, 95)] if known else None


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


def format_error_table(episodes: list[Episode]) -> str:
    """Markdown table of the pose errors, as median / 95th percentile."""
    lines = [
        "| Object | Position (mm) | Yaw (deg) | Height (mm) |",
        "| --- | --- | --- | --- |",
    ]
    for name, row in [*by_object(episodes).items(), ("**all**", summarize(episodes))]:
        cells = [row[key] for key in ("position_error_mm", "yaw_error_deg", "height_error_mm")]
        text = " | ".join("-" if c is None else f"{c[0]} / {c[1]}" for c in cells)
        lines.append(f"| {name} | {text} |")
    return "\n".join(lines)
