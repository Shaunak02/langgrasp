"""Executes a grasp in simulation and checks whether the object was lifted."""

from collections.abc import Callable
from enum import StrEnum

import mujoco
import numpy as np
from numpy.typing import NDArray

from langgrasp.config import GraspConfig, ObjectConfig
from langgrasp.grasp.ik import ArmIK, Unreachable
from langgrasp.grasp.planner import Grasp
from langgrasp.sim.robot import (
    ARM_ACTUATORS,
    GRIPPER_ACTUATOR,
    GRIPPER_CLOSED,
    GRIPPER_OPEN,
    OBSERVE_QPOS,
)
from langgrasp.sim.scene import Scene

KNOTS = 10  # IK solutions along a straight line
APPROACH_TIME, DESCEND_TIME, CLOSE_TIME, LIFT_TIME = 2.0, 2.0, 0.6, 1.5
SETTLE_TIME = 0.2

MAX_CANDIDATES = 10  # grasps checked for reachability

StepCallback = Callable[[], None]
JointVector = NDArray[np.float64]


class Outcome(StrEnum):
    SUCCESS = "success"
    NO_GRASP = "no_grasp"  # the planner found no feasible grasp
    UNREACHABLE = "unreachable"  # inverse kinematics failed
    NOT_LIFTED = "not_lifted"  # the object was missed, or slipped before the hold phase
    DROPPED = "dropped"  # lifted, then lost during the hold phase


class GraspController:
    def __init__(self, config: GraspConfig) -> None:
        self._config = config
        self._ik = ArmIK()

    def execute(
        self,
        scene: Scene,
        target: ObjectConfig,
        grasps: list[Grasp],
        on_step: StepCallback | None = None,
    ) -> Outcome:
        """Lift the target with the first reachable grasp.

        Changes the scene state. Ground truth is used only to judge success.
        """
        if not grasps:
            return Outcome.NO_GRASP
        path = self._reachable_path(grasps)
        if path is None:
            return Outcome.UNREACHABLE
        above, descent, lift = path

        config = self._config
        arm = _Arm(scene, on_step)
        body = scene.data.body(target.name)
        start_height = float(body.xipos[2])
        arm.grip(GRIPPER_OPEN)
        arm.follow([OBSERVE_QPOS, above], APPROACH_TIME)
        arm.follow([above, *descent], DESCEND_TIME)
        arm.wait(SETTLE_TIME)
        arm.grip(GRIPPER_CLOSED)
        arm.wait(CLOSE_TIME)
        arm.follow([descent[-1], *lift], LIFT_TIME)
        arm.wait(SETTLE_TIME)

        if body.xipos[2] - start_height < config.success_height:
            return Outcome.NOT_LIFTED
        for _ in range(round(config.hold_time / scene.model.opt.timestep)):
            arm.step()
            if body.xipos[2] - start_height < config.success_height:
                return Outcome.DROPPED
        return Outcome.SUCCESS

    def _reachable_path(
        self, grasps: list[Grasp]
    ) -> tuple[JointVector, list[JointVector], list[JointVector]] | None:
        """Joint pose above the object, path down to the grasp and path up again."""
        config = self._config
        for candidate in grasps[:MAX_CANDIDATES]:
            paths = []
            # Joint limits often allow only one of the two equivalent orientations.
            for grasp in (candidate, candidate.flipped()):
                x, y, z = grasp.position
                try:
                    above = self._ik.solve(np.array([x, y, config.pregrasp_height]), grasp.rotation)
                    descent = self._line(grasp, config.pregrasp_height, z, above)
                    lift = self._line(grasp, z, z + config.lift_height, descent[-1])
                except Unreachable:
                    continue
                paths.append((above, descent, lift))
            if paths:
                # A shorter joint motion also strays less from the direct way to the object.
                return min(paths, key=lambda path: float(np.abs(path[0] - OBSERVE_QPOS).max()))
        return None

    def _line(
        self, grasp: Grasp, from_z: float, to_z: float, start: JointVector
    ) -> list[JointVector]:
        """Joint path for a vertical straight line, each solution starting from the previous one."""
        path = []
        for height in np.linspace(from_z, to_z, KNOTS + 1)[1:]:
            start = self._ik.solve(np.append(grasp.position[:2], height), grasp.rotation, start)
            path.append(start)
        return path


class _Arm:
    def __init__(self, scene: Scene, on_step: StepCallback | None) -> None:
        self._model, self._data = scene.model, scene.data
        self._actuators = [scene.model.actuator(name).id for name in ARM_ACTUATORS]
        self._gripper = scene.model.actuator(GRIPPER_ACTUATOR).id
        self._on_step = on_step

    def step(self) -> None:
        mujoco.mj_step(self._model, self._data)
        if self._on_step is not None:
            self._on_step()

    def wait(self, duration: float) -> None:
        for _ in range(round(duration / self._model.opt.timestep)):
            self.step()

    def grip(self, command: float) -> None:
        self._data.ctrl[self._gripper] = command

    def follow(self, path: list[JointVector], duration: float) -> None:
        """Move through joint waypoints, starting and stopping smoothly."""
        waypoints = np.array(path)
        knots = np.linspace(0.0, 1.0, len(waypoints))
        steps = round(duration / self._model.opt.timestep)
        for step in range(1, steps + 1):
            t = step / steps
            progress = t**3 * (10 - 15 * t + 6 * t**2)  # minimum-jerk profile
            self._data.ctrl[self._actuators] = [
                np.interp(progress, knots, joint) for joint in waypoints.T
            ]
            self.step()
