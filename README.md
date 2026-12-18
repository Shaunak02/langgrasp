# langgrasp

Language-guided robot grasping in simulation. Given a command such as "pick up the mug", a
simulated Franka Panda arm finds the object with open-vocabulary vision models, locates it in 3D
from an RGB-D camera and grasps it.

**Status:** early development. Simulation and grasping with ground-truth object geometry work;
perception and language are next.

## Planned pipeline

```mermaid
flowchart LR
    C[Command] --> T[Target object]
    S[MuJoCo scene] --> I[RGB-D image]
    T --> M[2D mask]
    I --> M
    M --> P[Object point cloud]
    P --> G[Top-down grasp pose]
    G --> K[IK waypoints]
    K --> L[Lift and success check]
```

## Quick start

Needs [uv](https://docs.astral.sh/uv/) and Python 3.12. Runs on Windows and Linux, no GPU needed.

```
uv sync --extra viz
uv run python assets/download.py
uv run langgrasp run --scene 12 --object screwdriver --video outputs/screwdriver.mp4
```

Other commands:

```
uv run langgrasp scene --seed 12         # camera image, depth and object masks
uv run langgrasp benchmark --scenes 100  # oracle benchmark, about 7 minutes on 4 cores
```

## Results so far

Oracle benchmark: grasping with ground-truth geometry instead of camera images, which is the upper
bound for the full pipeline. An episode succeeds if the object is lifted at least 10 cm and held for
one second. Over 100 random scenes with 3 to 8 objects, **577 of 582 grasps succeeded (99.1 %, 95 %
interval 98.0 to 99.6 %)**. Details per object: [benchmarks/README.md](benchmarks/README.md).

## Development

```
uv run pre-commit install
uv run pytest
```

On a Linux machine without a display, set `MUJOCO_GL=egl`.

Design decisions are recorded in [docs/decisions.md](docs/decisions.md).

## License

MIT for the code. The robot and object models have their own licences, see
[assets/README.md](assets/README.md).
