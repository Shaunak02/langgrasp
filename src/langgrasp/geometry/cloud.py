"""Point clouds from a depth image and a mask.

World frame: the table surface is z = 0, z points up.
"""

import cv2
import numpy as np
from numpy.typing import NDArray

from langgrasp.sim.camera import Observation

Points = NDArray[np.float64]

VOXEL = 0.004
TABLE_CUTOFF = 0.004  # lower points cannot be told apart from the table
OBSTACLE_CUTOFF = 0.008  # above the noise of the table surface
OBSTACLE_X_MIN = 0.25  # the robot base is closer than this
COLUMN_LAYERS = 8


def back_project(
    depth: NDArray[np.float32],
    mask: NDArray[np.bool_],
    intrinsics: NDArray[np.float64],
    camera_to_world: NDArray[np.float64],
) -> Points:
    """World coordinates of the masked pixels.

    Inverse of the pinhole projection u = fx x / z + cx, v = fy y / z + cy, where z is the depth.
    """
    v, u = np.nonzero(mask)
    z = depth[v, u].astype(np.float64)
    x = (u - intrinsics[0, 2]) * z / intrinsics[0, 0]
    y = (v - intrinsics[1, 2]) * z / intrinsics[1, 1]
    rotation, translation = camera_to_world[:3, :3], camera_to_world[:3, 3]
    return np.asarray(np.column_stack([x, y, z]) @ rotation.T + translation)


def erode(mask: NDArray[np.bool_]) -> NDArray[np.bool_]:
    """Remove the outermost pixels, which may belong to the background."""
    smaller = cv2.erode(mask.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    return smaller if smaller.any() else mask


def object_cloud(observation: Observation, mask: NDArray[np.bool_]) -> Points:
    """Surface points of the masked object, without the table."""
    return _clean_cloud(observation, erode(mask))


def obstacle_cloud(observation: Observation, mask: NDArray[np.bool_]) -> Points:
    """Everything on the table except the masked object and the robot base."""
    # Growing the mask keeps border pixels of the target from turning into obstacles.
    others = ~cv2.dilate(mask.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    points = _clean_cloud(observation, others, cutoff=OBSTACLE_CUTOFF)
    return points[points[:, 0] > OBSTACLE_X_MIN]


def _clean_cloud(
    observation: Observation, mask: NDArray[np.bool_], cutoff: float = TABLE_CUTOFF
) -> Points:
    points = voxel_average(
        back_project(observation.depth, mask, observation.intrinsics, observation.camera_to_world)
    )
    return points[points[:, 2] > cutoff]


def voxel_average(points: Points, size: float = VOXEL) -> Points:
    """One averaged point per occupied voxel: evens out density and reduces depth noise."""
    if not len(points):
        return points
    _, index, count = np.unique(
        np.floor(points / size).astype(np.int64), axis=0, return_inverse=True, return_counts=True
    )
    sums = np.zeros((len(count), 3))
    np.add.at(sums, index.ravel(), points)
    return np.asarray(sums / count[:, None])


def fill_down(points: Points) -> Points:
    """Extend every point down to the table.

    The camera looks from above at an angle and misses the far side of an object. The upper edge of
    that side is visible, though, and objects rarely get narrower towards the table.
    """
    factors = np.linspace(0.0, 1.0, COLUMN_LAYERS)
    layers = np.repeat(points[None], COLUMN_LAYERS, axis=0)
    layers[:, :, 2] *= factors[:, None]
    return np.asarray(layers.reshape(-1, 3))
