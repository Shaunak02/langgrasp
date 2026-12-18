"""Inverse kinematics of the arm, solved on a model without objects."""

import mink
import numpy as np
from numpy.typing import NDArray

from langgrasp.sim.robot import TCP_SITE, panda_spec

# Elbow-up pose in the middle of the workspace: start of the search and preferred posture.
NOMINAL_QPOS = np.array([0.0, 0.2, 0.0, -2.2, 0.0, 2.4, 0.785])

POSITION_TOLERANCE = 5e-4  # m
ROTATION_TOLERANCE = 5e-3  # rad
MAX_ITERATIONS = 300
STEP = 0.1


class Unreachable(Exception):
    """No joint configuration reaches the requested pose."""


class ArmIK:
    def __init__(self) -> None:
        self._model = panda_spec().compile()
        self._configuration = mink.Configuration(self._model)
        self._tool = mink.FrameTask(TCP_SITE, "site", position_cost=1.0, orientation_cost=0.5)
        # A weak pull to the nominal pose fixes the seventh, redundant degree of freedom.
        self._posture = mink.PostureTask(self._model, cost=1e-3)
        self._posture.set_target(np.append(NOMINAL_QPOS, [0.04, 0.04]))
        self._limits = [mink.ConfigurationLimit(self._model)]

    def solve(
        self,
        position: NDArray[np.float64],
        rotation: NDArray[np.float64],
        start: NDArray[np.float64] = NOMINAL_QPOS,
    ) -> NDArray[np.float64]:
        """Joint angles that put the fingertips at a world pose."""
        transform = np.eye(4)
        transform[:3, :3], transform[:3, 3] = rotation, position
        self._tool.set_target(mink.SE3.from_matrix(transform))
        configuration = self._configuration
        configuration.update(np.append(start, [0.04, 0.04]))
        for _ in range(MAX_ITERATIONS):
            error = self._tool.compute_error(configuration)
            if (
                np.linalg.norm(error[:3]) < POSITION_TOLERANCE
                and np.linalg.norm(error[3:]) < ROTATION_TOLERANCE
            ):
                return np.array(configuration.q[:7])
            velocity = mink.solve_ik(
                configuration,
                [self._tool, self._posture],
                STEP,
                solver="daqp",
                damping=1e-6,
                limits=self._limits,
            )
            configuration.integrate_inplace(velocity, STEP)
        raise Unreachable(f"no solution for position {np.round(position, 3)}")

    def forward(self, qpos: NDArray[np.float64]) -> NDArray[np.float64]:
        """World pose of the fingertips as a 4x4 matrix."""
        self._configuration.update(np.append(qpos, [0.04, 0.04]))
        pose = self._configuration.get_transform_frame_to_world(TCP_SITE, "site")
        return np.asarray(pose.as_matrix())
