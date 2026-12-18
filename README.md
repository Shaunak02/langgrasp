# langgrasp

Language-guided robot grasping in simulation. Given a command such as "pick up the mug", a
simulated Franka Panda arm finds the object with open-vocabulary vision models, locates it in 3D
from an RGB-D camera and grasps it.

**Status:** early development. The tooling is in place; the pipeline is not implemented yet.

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

## Development

Needs [uv](https://docs.astral.sh/uv/) and Python 3.12. Runs on Windows and Linux.

```
uv sync
uv run pre-commit install
uv run pytest
```

On a Linux machine without a display, set `MUJOCO_GL=egl`.

Design decisions are recorded in [docs/decisions.md](docs/decisions.md).

## License

MIT
