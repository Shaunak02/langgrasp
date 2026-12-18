"""Video recording of an episode."""

from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from pathlib import Path

import mujoco

from langgrasp.sim.scene import Scene

FPS = 30
WIDTH, HEIGHT = 960, 720


@contextmanager
def record(scene: Scene, path: Path) -> Iterator[Callable[[], None]]:
    """Yield a function to call after every simulation step; it adds frames in real time."""
    try:
        import imageio_ffmpeg
    except ImportError as error:
        raise RuntimeError("video needs the viz extra: uv sync --extra viz") from error

    camera = mujoco.MjvCamera()
    camera.lookat[:] = [0.45, 0.0, 0.15]
    camera.distance, camera.azimuth, camera.elevation = 1.5, 140.0, -25.0
    path.parent.mkdir(parents=True, exist_ok=True)
    steps = round(1 / (FPS * scene.model.opt.timestep))
    count = 0
    with (
        mujoco.Renderer(scene.model, HEIGHT, WIDTH) as renderer,
        closing(imageio_ffmpeg.write_frames(str(path), (WIDTH, HEIGHT), fps=FPS)) as writer,
    ):
        writer.send(None)  # starts the encoder

        def on_step() -> None:
            nonlocal count
            if count % steps == 0:
                renderer.update_scene(scene.data, camera)
                writer.send(renderer.render().tobytes())
            count += 1

        yield on_step
