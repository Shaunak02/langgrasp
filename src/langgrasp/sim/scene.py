"""Random tabletop scenes. The same seed and configuration always give the same scene."""

from dataclasses import dataclass

import mujoco
import numpy as np
from numpy.typing import NDArray
from scipy.spatial import cKDTree

from langgrasp.config import ObjectConfig, SceneConfig
from langgrasp.sim.objects import object_spec, surface_points
from langgrasp.sim.robot import (
    ARM_ACTUATORS,
    ARM_JOINTS,
    FINGER_JOINTS,
    GRIPPER_ACTUATOR,
    GRIPPER_OPEN,
    OBSERVE_QPOS,
    panda_spec,
)

CAMERA = "rgbd"
DROP_HEIGHT = 0.003
FOOTPRINT_POINTS = 400


@dataclass(frozen=True)
class Placement:
    config: ObjectConfig
    x: float
    y: float
    yaw: float


@dataclass
class Scene:
    """Simulation with settled objects and the arm in its observation pose."""

    seed: int
    config: SceneConfig
    objects: tuple[ObjectConfig, ...]
    model: mujoco.MjModel
    data: mujoco.MjData

    def find(self, name: str) -> ObjectConfig:
        for obj in self.objects:
            if name in (obj.name, obj.category):
                return obj
        raise KeyError(f"no object {name!r} in scene {self.seed}")

    def object_pose(self, obj: ObjectConfig) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
        """Ground-truth position and rotation matrix in the world frame."""
        body = self.data.body(obj.name)
        return body.xpos.copy(), body.xmat.reshape(3, 3).copy()

    def object_points(self, obj: ObjectConfig) -> NDArray[np.float64]:
        """Ground-truth surface points in the world frame."""
        position, rotation = self.object_pose(obj)
        return np.asarray(surface_points(obj) @ rotation.T + position)


def sample_layout(config: SceneConfig, rng: np.random.Generator) -> list[Placement]:
    """Choose objects and non-overlapping upright poses."""
    by_category: dict[str, list[ObjectConfig]] = {}
    for obj in config.objects:
        by_category.setdefault(obj.category, []).append(obj)
    count = int(rng.integers(config.min_objects, config.max_objects + 1))
    categories = rng.choice(sorted(by_category), size=count, replace=False)
    objects = [by_category[c][rng.integers(len(by_category[c]))] for c in categories]

    # A bad first placement can make the rest impossible, so start over after a few failures.
    for _ in range(200):
        layout = _try_layout(objects, config, rng)
        if layout is not None:
            return layout
    raise RuntimeError(f"could not place {count} objects, the workspace is too small")


def _try_layout(
    objects: list[ObjectConfig], config: SceneConfig, rng: np.random.Generator
) -> list[Placement] | None:
    layout: list[Placement] = []
    placed: list[NDArray[np.float64]] = []
    for obj in objects:
        for _ in range(50):
            candidate = Placement(
                obj,
                x=float(rng.uniform(*config.workspace_x)),
                y=float(rng.uniform(*config.workspace_y)),
                yaw=float(rng.uniform(-np.pi, np.pi)),
            )
            footprint = _footprint(candidate)
            if all(_distance(footprint, other) >= config.min_gap for other in placed):
                layout.append(candidate)
                placed.append(footprint)
                break
        else:
            return None
    return layout


def _footprint(placement: Placement) -> NDArray[np.float64]:
    points = surface_points(placement.config)[:FOOTPRINT_POINTS, :2]
    c, s = np.cos(placement.yaw), np.sin(placement.yaw)
    return np.asarray(points @ np.array([[c, s], [-s, c]]) + [placement.x, placement.y])


def _distance(a: NDArray[np.float64], b: NDArray[np.float64]) -> float:
    return float(cKDTree(a).query(b)[0].min())


def build_scene(seed: int, config: SceneConfig) -> Scene:
    layout = sample_layout(config, np.random.default_rng(seed))
    model = _scene_spec(layout, config).compile()
    data = mujoco.MjData(model)
    for joint, actuator, angle in zip(ARM_JOINTS, ARM_ACTUATORS, OBSERVE_QPOS, strict=True):
        data.joint(joint).qpos = angle
        data.actuator(actuator).ctrl = angle
    for joint in FINGER_JOINTS:
        data.joint(joint).qpos = GRIPPER_OPEN
    data.actuator(GRIPPER_ACTUATOR).ctrl = GRIPPER_OPEN
    mujoco.mj_step(model, data, nstep=round(config.settle_time / model.opt.timestep))
    mujoco.mj_forward(model, data)
    return Scene(seed, config, tuple(p.config for p in layout), model, data)


def _scene_spec(layout: list[Placement], config: SceneConfig) -> mujoco.MjSpec:
    spec = panda_spec()
    spec.modelname = "langgrasp"
    spec.option.integrator = mujoco.mjtIntegrator.mjINT_IMPLICITFAST
    # Elliptic cones with a high friction impedance stop grasped objects from creeping.
    spec.option.cone = mujoco.mjtCone.mjCONE_ELLIPTIC
    spec.option.impratio = 10.0
    camera = config.camera
    spec.visual.global_.offwidth = max(camera.width, 1280)
    spec.visual.global_.offheight = max(camera.height, 960)
    spec.visual.headlight.ambient = [0.35, 0.35, 0.35]
    spec.visual.headlight.diffuse = [0.35, 0.35, 0.35]
    spec.visual.map.znear = 0.01

    world = spec.worldbody
    world.add_light(pos=[0.5, 0.6, 1.8], dir=[0.0, -0.3, -1.0], diffuse=[0.5, 0.5, 0.5])
    world.add_geom(
        name="table",
        type=mujoco.mjtGeom.mjGEOM_BOX,
        size=[0.6, 0.7, 0.05],
        pos=[0.35, 0.0, -0.05],
        rgba=[0.62, 0.52, 0.42, 1.0],
    )
    world.add_geom(
        name="floor",
        type=mujoco.mjtGeom.mjGEOM_PLANE,
        size=[3.0, 3.0, 0.1],
        pos=[0.0, 0.0, -0.7],
        rgba=[0.35, 0.37, 0.40, 1.0],
    )
    world.add_camera(
        name=CAMERA,
        pos=camera.position,
        quat=_look_at_quat(np.array(camera.position), np.array(camera.look_at)),
        fovy=camera.fovy_deg,
    )
    for placement in layout:
        frame = world.add_frame(
            pos=[placement.x, placement.y, DROP_HEIGHT],
            quat=[np.cos(placement.yaw / 2), 0.0, 0.0, np.sin(placement.yaw / 2)],
        )
        child = object_spec(placement.config)
        root = child.worldbody.first_body()
        root.name = "object"
        prefix = f"{placement.config.name}/"
        attached = frame.attach_body(root, prefix, "")
        attached.name = placement.config.name
        if not attached.joints:
            attached.add_freejoint()
    return spec


def _look_at_quat(position: NDArray[np.float64], target: NDArray[np.float64]) -> list[float]:
    """Orientation of a MuJoCo camera, which looks along its -z axis with y up."""
    z = position - target
    z /= np.linalg.norm(z)
    x = np.cross([0.0, 0.0, 1.0], z)
    x /= np.linalg.norm(x)
    quat = np.empty(4)
    mujoco.mju_mat2Quat(quat, np.column_stack([x, np.cross(z, x), z]).ravel())
    return [float(q) for q in quat]
