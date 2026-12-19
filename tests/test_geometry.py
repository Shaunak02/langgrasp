import numpy as np
import pytest

from langgrasp.geometry.cloud import back_project, erode, fill_down, voxel_average
from langgrasp.geometry.pose import estimate_pose, yaw_error

INTRINSICS = np.array([[500.0, 0.0, 320.0], [0.0, 500.0, 240.0], [0.0, 0.0, 1.0]])


def test_back_projection_inverts_projection() -> None:
    angle = 0.7
    camera_to_world = np.eye(4)
    camera_to_world[:3, :3] = [
        [1, 0, 0],
        [0, np.cos(angle), -np.sin(angle)],
        [0, np.sin(angle), np.cos(angle)],
    ]
    camera_to_world[:3, 3] = [0.3, -0.2, 1.0]
    depth = np.zeros((480, 640), np.float32)
    mask = np.zeros_like(depth, dtype=bool)
    mask[100, 450] = True
    depth[100, 450] = 1.25

    (world,) = back_project(depth, mask, INTRINSICS, camera_to_world)

    camera = np.linalg.inv(camera_to_world) @ [*world, 1.0]
    projected = INTRINSICS @ camera[:3]
    assert projected[:2] / projected[2] == pytest.approx([450, 100], abs=1e-4)
    assert camera[2] == pytest.approx(1.25)


def test_voxel_average_reduces_noise() -> None:
    rng = np.random.default_rng(0)
    points = np.column_stack([rng.uniform(0, 0.04, (20000, 2)), rng.normal(0.002, 0.0005, 20000)])
    averaged = voxel_average(points)
    assert len(averaged) < 250
    assert averaged[:, 2].std() < 0.0003
    assert voxel_average(np.empty((0, 3))).shape == (0, 3)


def test_fill_down_reaches_table_and_keeps_outline() -> None:
    points = np.array([[0.1, 0.2, 0.08], [0.3, 0.1, 0.02]])
    filled = fill_down(points)
    assert filled[:, 2].min() == 0.0
    assert filled[:, 2].max() == 0.08
    assert {tuple(xy) for xy in filled[:, :2]} == {(0.1, 0.2), (0.3, 0.1)}


def test_erode_never_removes_the_whole_mask() -> None:
    thin = np.zeros((10, 10), dtype=bool)
    thin[5] = True
    assert np.array_equal(erode(thin), thin)
    square = np.zeros((10, 10), dtype=bool)
    square[2:7, 2:7] = True
    assert erode(square).sum() == 9


@pytest.mark.parametrize("yaw_deg", [0, 30, 90, 170])
def test_pose_of_a_box(yaw_deg: int) -> None:
    yaw = np.radians(yaw_deg)
    rng = np.random.default_rng(0)
    points = rng.uniform(-0.5, 0.5, (20000, 3)) * [0.12, 0.04, 0.05] + [0, 0, 0.025]
    c, s = np.cos(yaw), np.sin(yaw)
    points[:, :2] = points[:, :2] @ np.array([[c, s], [-s, c]]) + [0.5, -0.1]

    pose = estimate_pose(points)

    assert pose.centre == pytest.approx([0.5, -0.1], abs=1e-3)
    assert np.degrees(yaw_error(pose.yaw, yaw)) < 1.5
    assert (pose.length, pose.width, pose.height) == pytest.approx((0.12, 0.04, 0.05), abs=2e-3)
    assert pose.elongated


def test_yaw_error_ignores_direction() -> None:
    assert yaw_error(0.1, np.pi + 0.1) == pytest.approx(0.0, abs=1e-9)
    assert yaw_error(0.05, np.pi - 0.05) == pytest.approx(0.1)
    assert yaw_error(0.0, np.pi / 2) == pytest.approx(np.pi / 2)
