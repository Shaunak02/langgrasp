import numpy as np
import pytest
from numpy.typing import NDArray

from langgrasp.config import GraspConfig
from langgrasp.grasp.planner import plan_grasps

NOTHING = np.empty((0, 3))


def box(size: tuple[float, float, float], yaw: float = 0.0, x: float = 0.5) -> NDArray[np.float64]:
    """Surface points of a box standing on the table."""
    rng = np.random.default_rng(0)
    points = rng.uniform(-0.5, 0.5, (6000, 3))
    axis = rng.integers(3, size=len(points))
    points[np.arange(len(points)), axis] = rng.choice([-0.5, 0.5], size=len(points))
    points = points * size + [0.0, 0.0, size[2] / 2]
    c, s = np.cos(yaw), np.sin(yaw)
    return np.asarray(points @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]]) + [x, 0.0, 0.0])


@pytest.mark.parametrize("yaw_deg", [0, 25, 90, 140])
def test_closes_on_narrow_side(grasp_config: GraspConfig, yaw_deg: int) -> None:
    grasp = plan_grasps(box((0.12, 0.04, 0.06), np.radians(yaw_deg)), NOTHING, grasp_config)[0]
    # The narrow side is the box's y axis. The gripper is symmetric under half a turn.
    error = (np.degrees(grasp.yaw) - yaw_deg - 90 + 90) % 180 - 90
    assert abs(error) < 6
    assert grasp.width == pytest.approx(0.04, abs=0.004)
    assert grasp.position[:2] == pytest.approx([0.5, 0.0], abs=0.006)


def test_fingertips_stay_above_table(grasp_config: GraspConfig) -> None:
    for height in (0.01, 0.03, 0.15):
        grasps = plan_grasps(box((0.12, 0.04, height)), NOTHING, grasp_config)
        assert grasps
        assert all(grasp.position[2] >= grasp_config.table_clearance for grasp in grasps)


def test_no_grasp_for_wide_object(grasp_config: GraspConfig) -> None:
    assert plan_grasps(box((0.10, 0.10, 0.05)), NOTHING, grasp_config) == []


def test_avoids_neighbour(grasp_config: GraspConfig) -> None:
    target = box((0.05, 0.05, 0.06))
    neighbour = box((0.02, 0.2, 0.15), x=0.55)  # blocks a finger in x
    free = plan_grasps(target, NOTHING, grasp_config)
    blocked = plan_grasps(target, neighbour, grasp_config)
    assert 0 < len(blocked) < len(free)
    assert all(abs(np.sin(grasp.yaw)) > 0.7 for grasp in blocked)  # opens along y


def test_rotation_points_down(grasp_config: GraspConfig) -> None:
    grasp = plan_grasps(box((0.12, 0.04, 0.06)), NOTHING, grasp_config)[0]
    rotation = grasp.rotation
    assert rotation.T @ rotation == pytest.approx(np.eye(3), abs=1e-9)
    assert np.linalg.det(rotation) == pytest.approx(1.0)
    assert rotation[:, 2] == pytest.approx([0.0, 0.0, -1.0])
