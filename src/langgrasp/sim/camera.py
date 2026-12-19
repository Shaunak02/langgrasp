"""RGB-D rendering with ground-truth object masks."""

from dataclasses import dataclass
from pathlib import Path

import mujoco
import numpy as np
from numpy.typing import NDArray
from PIL import Image

from langgrasp.sim.scene import CAMERA, Scene

REGION_MARGIN = 0.05
REGION_HEIGHT = 0.10  # above the centre of the tallest object


@dataclass(frozen=True)
class Observation:
    """One RGB-D image.

    Camera frame as in OpenCV: x right, y down, z forward. Depth is the z coordinate in metres.
    """

    rgb: NDArray[np.uint8]
    depth: NDArray[np.float32]
    intrinsics: NDArray[np.float64]
    camera_to_world: NDArray[np.float64]


def observe(scene: Scene) -> tuple[Observation, dict[str, NDArray[np.bool_]]]:
    """Render the scene camera. Returns the image and one visible-pixel mask per object."""
    camera = scene.config.camera
    with mujoco.Renderer(scene.model, camera.height, camera.width) as renderer:
        renderer.update_scene(scene.data, camera=CAMERA)
        rgb = renderer.render().copy()
        renderer.enable_depth_rendering()
        depth = _add_noise(renderer.render(), camera.depth_noise, scene.seed)
        renderer.disable_depth_rendering()
        renderer.enable_segmentation_rendering()
        segmentation = renderer.render().copy()

    is_geom = segmentation[:, :, 1] == mujoco.mjtObj.mjOBJ_GEOM
    body = np.where(is_geom, scene.model.geom_bodyid[segmentation[:, :, 0]], -1)
    masks = {obj.name: body == scene.model.body(obj.name).id for obj in scene.objects}
    observation = Observation(rgb, depth, intrinsics(scene), camera_to_world(scene))
    return observation, masks


def _add_noise(depth: NDArray[np.float32], at_one_metre: float, seed: int) -> NDArray[np.float32]:
    """Independent noise per pixel. For stereo cameras the error grows with the squared distance."""
    noise = np.random.default_rng(seed).standard_normal(depth.shape, dtype=np.float32)
    return np.asarray(depth + at_one_metre * depth**2 * noise, dtype=np.float32)


def intrinsics(scene: Scene) -> NDArray[np.float64]:
    camera = scene.config.camera
    focal = camera.height / 2 / np.tan(np.radians(camera.fovy_deg) / 2)
    # Pixel centres are at integer coordinates.
    cx, cy = (camera.width - 1) / 2, (camera.height - 1) / 2
    return np.array([[focal, 0.0, cx], [0.0, focal, cy], [0.0, 0.0, 1.0]])


def camera_to_world(scene: Scene) -> NDArray[np.float64]:
    camera = scene.data.camera(CAMERA)
    transform = np.eye(4)
    # MuJoCo cameras have y up and look along -z, OpenCV ones have y down and look along +z.
    transform[:3, :3] = camera.xmat.reshape(3, 3) * [1.0, -1.0, -1.0]
    transform[:3, 3] = camera.xpos
    return transform


def workspace_region(scene: Scene) -> tuple[float, float, float, float]:
    """Image area (left, top, right, bottom) that can contain the centre of an object."""
    config = scene.config
    corners = np.array(
        [
            [x, y, z, 1.0]
            for x in (config.workspace_x[0] - REGION_MARGIN, config.workspace_x[1] + REGION_MARGIN)
            for y in (config.workspace_y[0] - REGION_MARGIN, config.workspace_y[1] + REGION_MARGIN)
            for z in (0.0, REGION_HEIGHT)
        ]
    )
    camera = (np.linalg.inv(camera_to_world(scene)) @ corners.T)[:3]
    u, v, depth = intrinsics(scene) @ camera
    u, v = u / depth, v / depth
    return float(u.min()), float(v.min()), float(u.max()), float(v.max())


def save_images(
    observation: Observation, masks: dict[str, NDArray[np.bool_]], folder: Path
) -> None:
    """Write rgb.png, depth.png (16 bit, millimetres) and one mask per object."""
    folder.mkdir(parents=True, exist_ok=True)
    Image.fromarray(observation.rgb).save(folder / "rgb.png")
    millimetres = np.clip(observation.depth * 1000, 0, np.iinfo(np.uint16).max)
    Image.fromarray(millimetres.round().astype(np.uint16)).save(folder / "depth.png")
    for name, mask in masks.items():
        Image.fromarray(mask.astype(np.uint8) * 255).save(folder / f"mask_{name}.png")
