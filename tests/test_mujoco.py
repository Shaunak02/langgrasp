"""Checks that the simulator works on this machine: physics, RGB, depth and segmentation."""

import os

import mujoco
import numpy as np
import pytest

BOX_HALF_SIZE = 0.05
CAMERA_HEIGHT = 1.0

SCENE = f"""
<mujoco>
  <worldbody>
    <light pos="0 0 2"/>
    <camera name="top" pos="0 0 {CAMERA_HEIGHT}" fovy="45"/>
    <geom name="floor" type="plane" size="1 1 0.1" rgba="0.2 0.2 0.2 1"/>
    <body pos="0 0 0.2">
      <freejoint/>
      <geom name="box" type="box" size="{BOX_HALF_SIZE} {BOX_HALF_SIZE} {BOX_HALF_SIZE}"
            rgba="1 0 0 1"/>
    </body>
  </worldbody>
</mujoco>
"""


@pytest.fixture
def settled() -> tuple[mujoco.MjModel, mujoco.MjData]:
    """Scene after the box has fallen onto the floor."""
    model = mujoco.MjModel.from_xml_string(SCENE)
    data = mujoco.MjData(model)
    mujoco.mj_step(model, data, nstep=1000)
    return model, data


def test_box_comes_to_rest_on_floor(settled: tuple[mujoco.MjModel, mujoco.MjData]) -> None:
    _, data = settled
    assert data.qpos[2] == pytest.approx(BOX_HALF_SIZE, abs=1e-3)


def test_render_rgb_depth_segmentation(settled: tuple[mujoco.MjModel, mujoco.MjData]) -> None:
    model, data = settled
    try:
        renderer = mujoco.Renderer(model, height=120, width=160)
    except Exception as error:
        # Set in CI where a GL backend is installed, so a broken setup cannot pass as a skip.
        if os.environ.get("LANGGRASP_REQUIRE_GL") == "1":
            raise
        pytest.skip(f"no usable OpenGL context: {error}")

    with renderer:
        renderer.update_scene(data, camera="top")
        red, green, _ = renderer.render()[60, 80]
        assert red > 2 * int(green)

        renderer.enable_depth_rendering()
        depth = renderer.render()
        # Depth is the distance along the optical axis, in metres.
        assert depth[60, 80] == pytest.approx(CAMERA_HEIGHT - 2 * BOX_HALF_SIZE, abs=5e-3)
        assert depth[5, 5] == pytest.approx(CAMERA_HEIGHT, abs=5e-3)
        renderer.disable_depth_rendering()

        renderer.enable_segmentation_rendering()
        geom_ids = renderer.render()[:, :, 0]
        assert geom_ids[60, 80] == model.geom("box").id
        assert np.count_nonzero(geom_ids == model.geom("box").id) > 100
