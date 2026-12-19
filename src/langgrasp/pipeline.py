"""From a camera image and a mask to grasp candidates."""

import numpy as np
from numpy.typing import NDArray

from langgrasp.config import GraspConfig
from langgrasp.geometry.cloud import fill_down, object_cloud, obstacle_cloud
from langgrasp.grasp.planner import Grasp, plan_grasps
from langgrasp.sim.camera import Observation


def grasps_from_camera(
    observation: Observation, mask: NDArray[np.bool_], config: GraspConfig
) -> list[Grasp]:
    """Grasps for the masked object, best first. Uses no ground truth."""
    target = fill_down(object_cloud(observation, mask))
    obstacles = fill_down(obstacle_cloud(observation, mask))
    return plan_grasps(target, obstacles, config)
