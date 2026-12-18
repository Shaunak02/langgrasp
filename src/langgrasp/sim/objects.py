"""Loading of scanned objects and their ground-truth surface geometry."""

from functools import lru_cache

import mujoco
import numpy as np
from numpy.typing import NDArray

from langgrasp.config import ObjectConfig, assets_dir

SURFACE_POINTS = 4000


def object_spec(config: ObjectConfig) -> mujoco.MjSpec:
    """Scaled model of one object with the configured mass."""
    spec = _scaled_spec(config.model, config.scale, density=1000.0)
    solid_mass = float(spec.compile().body_mass.sum())
    return _scaled_spec(config.model, config.scale, density=1000.0 * config.mass / solid_mass)


def _scaled_spec(model: str, scale: float, density: float) -> mujoco.MjSpec:
    path = assets_dir() / "objects" / model / "model.xml"
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing, run: python assets/download.py")
    spec = mujoco.MjSpec.from_file(str(path))
    # Absolute, because the directory is resolved again after attaching to the scene.
    spec.meshdir = spec.texturedir = str(path.parent.resolve())
    for mesh in spec.meshes:
        mesh.scale = [scale, scale, scale]
    for geom in spec.geoms:
        geom.density = density
        if geom.contype:
            geom.condim = 4  # adds torsional friction, so a grasped object does not spin
            geom.friction = [0.8, 0.01, 0.0001]
    return spec


@lru_cache(maxsize=64)
def surface_points(config: ObjectConfig) -> NDArray[np.float64]:
    """Points spread uniformly over the visual mesh, in the object frame."""
    model = object_spec(config).compile()
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    corners = []
    for geom in range(model.ngeom):
        if model.geom_contype[geom]:
            continue
        mesh = model.geom_dataid[geom]
        first, count = model.mesh_vertadr[mesh], model.mesh_vertnum[mesh]
        vertices = model.mesh_vert[first : first + count].astype(np.float64)
        vertices = vertices @ data.geom_xmat[geom].reshape(3, 3).T + data.geom_xpos[geom]
        first, count = model.mesh_faceadr[mesh], model.mesh_facenum[mesh]
        corners.append(vertices[model.mesh_face[first : first + count]])
    return _sample_triangles(np.concatenate(corners), SURFACE_POINTS)


def _sample_triangles(corners: NDArray[np.float64], count: int) -> NDArray[np.float64]:
    """Uniform samples on triangles given as an array of shape (n, 3, 3)."""
    rng = np.random.default_rng(0)
    a, b, c = corners[:, 0], corners[:, 1], corners[:, 2]
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    chosen = rng.choice(len(corners), size=count, p=area / area.sum())
    u, v = rng.random((2, count, 1))
    outside = u + v > 1
    u, v = np.where(outside, 1 - u, u), np.where(outside, 1 - v, v)
    return np.asarray(a[chosen] + u * (b - a)[chosen] + v * (c - a)[chosen])
