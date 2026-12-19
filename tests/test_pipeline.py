import numpy as np
import pytest
from gl import require_gl

from langgrasp.config import GraspConfig, SceneConfig
from langgrasp.eval.pipeline import Result, Task, format_table, grasp_scene, make_tasks, summarize
from langgrasp.language.command import parse_command
from langgrasp.sim.camera import observe
from langgrasp.sim.scene import build_scene

pytestmark = pytest.mark.needs_assets
SEED = 1001


def test_commands_parse_back_to_the_prompts(scene_config: SceneConfig) -> None:
    scene = build_scene(SEED, scene_config)
    tasks = make_tasks(SEED, scene_config)
    assert tasks == make_tasks(SEED, scene_config)
    for task in tasks:
        obj = scene.find(task.target)
        assert parse_command(task.command) == getattr(obj, task.kind)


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
    tasks = [Task("pick up the coffee jar", "category", target)] * len(found)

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
