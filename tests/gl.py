import os

import mujoco
import pytest


def require_gl() -> None:
    """Skip the test without OpenGL, or fail if LANGGRASP_REQUIRE_GL=1 (set in CI on Linux)."""
    model = mujoco.MjModel.from_xml_string("<mujoco/>")
    try:
        mujoco.Renderer(model, 8, 8).close()
    except Exception as error:
        if os.environ.get("LANGGRASP_REQUIRE_GL") == "1":
            raise
        pytest.skip(f"no usable OpenGL context: {error}")
