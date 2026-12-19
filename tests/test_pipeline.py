import numpy as np
import pytest
from gl import require_gl

from langgrasp.config import GraspConfig, SceneConfig
from langgrasp.eval.pipeline import (
    KINDS,
    Result,
    Task,
    format_table,
    grasp_scene,
    make_tasks,
    name_requests,
    summarize,
)
from langgrasp.language.command import parse_command
from langgrasp.perception.base import Image
from langgrasp.sim.camera import observe
from langgrasp.sim.scene import build_scene

pytestmark = pytest.mark.needs_assets
SEED = 1001


class FakeReasoner:
    def name_objects(self, request: str, rgb: Image | None = None) -> list[str]:
        return [f"first {request}", "second"]


def test_tasks_contain_the_prompts(scene_config: SceneConfig) -> None:
    scene = build_scene(SEED, scene_config)
    names = name_requests(FakeReasoner(), scene_config)
    tasks = make_tasks(SEED, scene_config, names)
    assert tasks == make_tasks(SEED, scene_config, names)
    assert {task.kind for task in tasks} == set(KINDS)
    for task in tasks:
        obj = scene.find(task.target)
        if task.kind == "indirect":
            request = parse_command(task.command)
            assert request in [parse_command(phrase) for phrase in obj.indirect]
            assert task.prompts == (f"first {request}", "second")
        elif task.kind == "indirect_rules":
            assert task.prompts == (parse_command(task.command),)
        else:
            assert task.prompts == (getattr(obj, task.kind),)


def test_indirect_tasks_are_optional(scene_config: SceneConfig) -> None:
    kinds = {task.kind for task in make_tasks(SEED, scene_config, {})}
    assert kinds == {"category", "description"}


def test_failures_are_traced_to_the_right_stage(
    scene_config: SceneConfig, grasp_config: GraspConfig
) -> None:
    require_gl()
    scene = build_scene(SEED, scene_config)
    _, truth = observe(scene)
    target, other = scene.find("coffee jar").name, scene.find("bowl").name
    # Only the top rows of the mask: still the right object, but useless for grasping.
    rows = np.flatnonzero(truth[target].any(axis=1))
    partial = truth[target].copy()
    partial[rows[0] + len(rows) // 5 :] = False
    nothing = np.zeros_like(partial)
    nothing[:5, :5] = True
    found = [(truth[target], 0.9), None, (truth[other], 0.9), (nothing, 0.9), (partial, 0.9)]
    tasks = [Task("pick up the coffee jar", "category", target, ("coffee jar",))] * len(found)

    episodes = grasp_scene(SEED, tasks, found, scene_config, grasp_config)

    assert [e.result for e in episodes[:4]] == [
        Result.SUCCESS,
        Result.NOT_FOUND,
        Result.WRONG_OBJECT,
        Result.WRONG_OBJECT,
    ]
    assert episodes[4].result in (Result.SUCCESS, Result.MASK)
    assert summarize(episodes)["episodes"] == len(found)
    assert "**all**" in format_table(episodes)
