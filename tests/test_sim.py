import numpy as np
import pytest
from gl import require_gl

from langgrasp.config import GraspConfig, SceneConfig
from langgrasp.eval.grasping import oracle_grasps, run_scene
from langgrasp.grasp.controller import GraspController, Outcome
from langgrasp.grasp.ik import ArmIK, Unreachable
from langgrasp.sim.camera import observe
from langgrasp.sim.scene import Scene, build_scene, sample_layout

pytestmark = pytest.mark.needs_assets


@pytest.fixture(scope="module")
def scene(scene_config: SceneConfig) -> Scene:
    return build_scene(0, scene_config)


def test_same_seed_gives_same_scene(scene: Scene, scene_config: SceneConfig) -> None:
    again = build_scene(0, scene_config)
    assert again.objects == scene.objects
    assert np.array_equal(again.data.qpos, scene.data.qpos)
    assert not np.array_equal(build_scene(1, scene_config).data.qpos, scene.data.qpos)


def test_layouts_follow_config(scene_config: SceneConfig) -> None:
    for seed in range(20):
        layout = sample_layout(scene_config, np.random.default_rng(seed))
        assert scene_config.min_objects <= len(layout) <= scene_config.max_objects
        categories = [placement.config.category for placement in layout]
        assert len(set(categories)) == len(categories)


def test_objects_have_configured_mass_and_rest_on_table(scene: Scene) -> None:
    for obj in scene.objects:
        assert scene.model.body(obj.name).mass[0] == pytest.approx(obj.mass, rel=1e-3)
        assert scene.object_points(obj)[:, 2].min() == pytest.approx(0.0, abs=0.004)


def test_camera_geometry_matches_ground_truth(scene: Scene) -> None:
    """Back-projected mask pixels must lie on the surface of the right object."""
    require_gl()
    observation, masks = observe(scene)
    inverse = np.linalg.inv(observation.intrinsics)
    for obj in scene.objects:
        v, u = np.nonzero(masks[obj.name])
        rays = inverse @ np.stack([u, v, np.ones_like(u)])
        camera = np.vstack([rays * observation.depth[v, u], np.ones(len(u))])
        world = (observation.camera_to_world @ camera)[:3].T
        surface = scene.object_points(obj)
        distance = np.linalg.norm(world[::20, None] - surface[None], axis=2).min(axis=1)
        assert np.median(distance) < 0.003, obj.name


def test_ik_reaches_pose_and_rejects_far_targets(scene: Scene) -> None:
    ik = ArmIK()
    rotation = np.diag([1.0, -1.0, -1.0])
    target = np.array([0.5, 0.2, 0.1])
    pose = ik.forward(ik.solve(target, rotation))
    assert pose[:3, 3] == pytest.approx(target, abs=1e-3)
    assert pose[:3, :3] == pytest.approx(rotation, abs=1e-2)
    with pytest.raises(Unreachable):
        ik.solve(np.array([1.5, 0.0, 0.1]), rotation)


def test_oracle_lifts_mug(scene_config: SceneConfig, grasp_config: GraspConfig) -> None:
    mugs = tuple(obj for obj in scene_config.objects if obj.name == "yellow_mug")
    only_mug = scene_config.model_copy(update={"objects": mugs, "min_objects": 1, "max_objects": 1})
    scene = build_scene(0, only_mug)
    grasps = oracle_grasps(scene, mugs[0], grasp_config)
    assert GraspController(grasp_config).execute(scene, mugs[0], grasps) == Outcome.SUCCESS


def test_no_grasps_is_reported(scene: Scene, grasp_config: GraspConfig) -> None:
    outcome = GraspController(grasp_config).execute(scene, scene.objects[0], [])
    assert outcome == Outcome.NO_GRASP


def test_depth_image_gives_accurate_poses_and_grasps(
    scene_config: SceneConfig, grasp_config: GraspConfig
) -> None:
    require_gl()
    episodes = run_scene(1001, scene_config, grasp_config, "depth")
    errors = [e.position_error_mm for e in episodes if e.position_error_mm is not None]
    assert len(errors) == len(episodes)
    assert np.median(errors) < 10
    assert sum(e.outcome == Outcome.SUCCESS for e in episodes) >= len(episodes) - 1
