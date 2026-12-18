"""Franka Panda model and the names the rest of the code relies on."""

import mujoco
import numpy as np

from langgrasp.config import assets_dir

ARM_JOINTS = tuple(f"joint{i}" for i in range(1, 8))
ARM_ACTUATORS = tuple(f"actuator{i}" for i in range(1, 8))
FINGER_JOINTS = ("finger_joint1", "finger_joint2")
GRIPPER_ACTUATOR = "actuator8"
# Finger position targets in metres. The closed target lies beyond contact, so the gripper always
# pushes with its force limit, whatever the width of the object.
GRIPPER_OPEN, GRIPPER_CLOSED = 0.04, -0.06
GRIPPER_FORCE = 20.0  # N, shared by both fingers

TCP_SITE = "tcp"  # between the fingertips; z points out of the hand, y along the opening
TCP_OFFSET = 0.112  # from the hand frame to the end of the fingertips

# Arm folded back over its base, so that it does not hide the table from the camera.
OBSERVE_QPOS = np.array([0.0, -1.2, 0.0, -2.6, 0.0, 2.2, 0.785])


def panda_spec() -> mujoco.MjSpec:
    path = assets_dir() / "panda" / "panda.xml"
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing, run: python assets/download.py")
    spec = mujoco.MjSpec.from_file(str(path))
    spec.meshdir = str((path.parent / "assets").resolve())
    for key in list(spec.keys):
        spec.delete(key)  # its size would not match once objects are added
    for body in spec.bodies[1:]:
        body.gravcomp = 1.0  # the real arm's controller compensates gravity as well
    _use_force_limited_gripper(spec.actuator(GRIPPER_ACTUATOR))
    for name in FINGER_JOINTS:
        # With the default soft limits the fingers are pushed several millimetres into each other.
        spec.joint(name).solref_limit = [0.004, 1.0]
        spec.joint(name).solimp_limit = [0.99, 0.999, 0.0005, 0.5, 2.0]
    spec.body("hand").add_site(name=TCP_SITE, pos=[0.0, 0.0, TCP_OFFSET])
    return spec


def _use_force_limited_gripper(actuator: mujoco.MjsActuator) -> None:
    """Replace the original soft spring, which grips thin objects with only 1-2 N."""
    stiffness, damping = 1000.0, 40.0
    actuator.gainprm[0] = stiffness
    actuator.biasprm[:3] = [0.0, -stiffness, -damping]
    actuator.ctrlrange = [GRIPPER_CLOSED, GRIPPER_OPEN]
    actuator.forcerange = [-GRIPPER_FORCE, GRIPPER_FORCE]
