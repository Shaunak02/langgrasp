"""Position, orientation and size of an object standing on the table."""

from dataclasses import dataclass

import cv2
import numpy as np
from numpy.typing import NDArray

from langgrasp.geometry.cloud import Points

MIN_ELONGATION = 1.3  # below this the long side of an object is not well defined


@dataclass(frozen=True)
class ObjectPose:
    """Smallest rectangle around the object seen from above, and its height."""

    centre: NDArray[np.float64]  # x, y
    yaw: float  # direction of the long side, in [0, pi)
    length: float
    width: float
    height: float

    @property
    def elongated(self) -> bool:
        return self.length >= MIN_ELONGATION * self.width


def estimate_pose(points: Points) -> ObjectPose:
    corners = cv2.boxPoints(cv2.minAreaRect(points[:, :2].astype(np.float32))).astype(np.float64)
    sides = corners[1] - corners[0], corners[2] - corners[1]
    long, short = sorted(sides, key=lambda side: -float(np.linalg.norm(side)))
    return ObjectPose(
        centre=corners.mean(axis=0),
        yaw=float(np.arctan2(long[1], long[0]) % np.pi),
        length=float(np.linalg.norm(long)),
        width=float(np.linalg.norm(short)),
        height=float(points[:, 2].max()),
    )


def yaw_error(a: float, b: float) -> float:
    """Angle between two undirected axes, in [0, pi / 2]."""
    difference = abs(a - b) % np.pi
    return float(min(difference, np.pi - difference))
