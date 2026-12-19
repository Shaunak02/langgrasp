"""Top-down parallel-jaw grasps from a point cloud.

The planner only sees points, so it works the same on ground-truth surfaces and on camera data.
"""

from dataclasses import dataclass, replace

import numpy as np
from numpy.typing import NDArray

from langgrasp.config import GraspConfig

# Panda hand seen from above, in metres. u is the opening direction, w the horizontal normal to it.
FINGER_HALF_WIDTH = 0.011  # along w
FINGER_OUTER = 0.062  # along u, outside of the open fingers
PALM_HALF_U, PALM_HALF_W = 0.105, 0.034
PALM_HEIGHT = 0.045  # underside of the palm above the fingertips
PAD_HEIGHT = 0.017  # rubber pad, measured up from the fingertips

MARGIN = 0.004
OFFSETS = tuple(0.01 * i for i in range(-8, 9))  # grasp positions along w
OFFSET_WEIGHT, SLANT_WEIGHT = 0.5, 2.0  # relative to the width in the cost
MIN_ENGAGEMENT = 0.018  # object height between the pads, unless the fingers are at the table
PAD_STRIPS = 3  # strips per direction used to measure how slanted a contact is
MAX_SLANT = 0.010  # depth change of the surface across one pad


@dataclass(frozen=True)
class Grasp:
    """Gripper pose: fingertip centre and direction of the opening (angle from world x)."""

    position: NDArray[np.float64]
    yaw: float
    width: float
    cost: float  # lower is better

    @property
    def rotation(self) -> NDArray[np.float64]:
        """Orientation of the tool frame: z down, y along the opening."""
        y = np.array([np.cos(self.yaw), np.sin(self.yaw), 0.0])
        z = np.array([0.0, 0.0, -1.0])
        return np.column_stack([np.cross(y, z), y, z])

    def flipped(self) -> "Grasp":
        """The same grasp with the two fingers swapped."""
        return replace(self, yaw=self.yaw + np.pi)


def plan_grasps(
    target: NDArray[np.float64], obstacles: NDArray[np.float64], config: GraspConfig
) -> list[Grasp]:
    """Collision-free grasps, best first. Empty if there is none.

    target and obstacles are world-frame points of shape (n, 3); obstacles excludes the table.
    The best grasp is narrow, near the centre, and closes on vertical, parallel surfaces. Slanted
    surfaces are bad because the squeezed object slides out of the hand.
    """
    if not len(target):
        return []
    centre = target[:, :2].mean(axis=0)
    # The gripper is symmetric, so half a turn is enough.
    candidates = (
        _grasp_at(target, obstacles, centre, yaw * np.pi / config.yaw_steps, offset, depth, config)
        for yaw in range(config.yaw_steps)
        for offset in OFFSETS
        for depth in config.finger_depths
    )
    return sorted((g for g in candidates if g is not None), key=lambda g: g.cost)


def _grasp_at(
    target: NDArray[np.float64],
    obstacles: NDArray[np.float64],
    centre: NDArray[np.float64],
    yaw: float,
    offset: float,
    depth: float,
    config: GraspConfig,
) -> Grasp | None:
    axes = np.array([[np.cos(yaw), np.sin(yaw)], [-np.sin(yaw), np.cos(yaw)]])
    u, w = ((target[:, :2] - centre) @ axes.T).T
    w = w - offset
    z = target[:, 2]

    under_palm = (np.abs(u) < PALM_HALF_U) & (np.abs(w) < PALM_HALF_W)
    if not under_palm.any():
        return None
    tip = max(config.table_clearance, float(z[under_palm].max()) - depth)

    between = (np.abs(w) < FINGER_HALF_WIDTH) & (z > tip)
    pads = between & (z < tip + PAD_HEIGHT)
    if not pads.any():
        return None
    across = _strips(w[between], -FINGER_HALF_WIDTH, FINGER_HALF_WIDTH)
    tops = [z[between][across == i].max(initial=0.0) for i in range(PAD_STRIPS)]
    if tip > config.table_clearance and min(tops) - tip < MIN_ENGAGEMENT:
        return None
    # The object has to fill the whole width of the pads, but may be lower than they are high.
    top = min(float(z[pads].max()), tip + PAD_HEIGHT)
    slant = max(
        _slant(u[pads], _strips(w[pads], -FINGER_HALF_WIDTH, FINGER_HALF_WIDTH)),
        _slant(u[pads], _strips(z[pads], tip, top)),
    )
    if slant > MAX_SLANT:
        return None
    low, high = float(u[between].min()), float(u[between].max())
    if high - low > config.max_width:
        return None

    shift = (low + high) / 2
    position = np.append(centre + np.array([shift, offset]) @ axes, tip)
    if len(obstacles):
        u, w = ((obstacles[:, :2] - position[:2]) @ axes.T).T
        if _collides(u, w, obstacles[:, 2] - tip):
            return None
    return Grasp(
        position,
        yaw,
        high - low,
        cost=high - low + OFFSET_WEIGHT * abs(offset) + SLANT_WEIGHT * slant,
    )


def _strips(values: NDArray[np.float64], start: float, stop: float) -> NDArray[np.int_]:
    """Index of the strip of the pad that each value falls into."""
    return np.minimum((values - start) / (stop - start) * PAD_STRIPS, PAD_STRIPS - 1).astype(int)


def _slant(u: NDArray[np.float64], strip: NDArray[np.int_]) -> float:
    """How far the two contact surfaces recede from strip to strip, for the worse side.

    Infinite if a strip has no surface.
    """
    strips = [u[strip == i] for i in range(PAD_STRIPS)]
    if any(len(points) < 2 for points in strips):
        return np.inf
    sides = np.array([[points.min(), points.max()] for points in strips])
    return float(np.ptp(sides, axis=0).max())


def _collides(u: NDArray[np.float64], w: NDArray[np.float64], above: NDArray[np.float64]) -> bool:
    """Whether points hit the open hand while it moves straight down to the grasp."""
    fingers = (
        (np.abs(w) < FINGER_HALF_WIDTH + MARGIN)
        & (np.abs(u) < FINGER_OUTER + MARGIN)
        & (above > -MARGIN)
    )
    palm = (
        (np.abs(w) < PALM_HALF_W + MARGIN)
        & (np.abs(u) < PALM_HALF_U + MARGIN)
        & (above > PALM_HEIGHT - MARGIN)
    )
    return bool((fingers | palm).any())
