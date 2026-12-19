# langgrasp

Language-guided robot grasping in simulation. Given a command such as "pick up the mug", a
simulated Franka Panda arm finds the object with open-vocabulary vision models, locates it in 3D
from an RGB-D camera and grasps it.

**Status:** early development. Finding an object in the camera image from text works, and so does
grasping from the depth image. Connecting the two is next.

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
uv run langgrasp benchmark oracle        # 100 scenes, about 7 minutes on 4 cores
uv run langgrasp benchmark geometry      # the same with camera data instead of ground truth
```

Finding objects from text needs the vision models (about 800 MB, downloaded on first use):

```
uv sync --extra viz --extra perception
uv run langgrasp perceive --scene 12 --prompt "toy dinosaur"
uv run langgrasp benchmark perception    # 100 scenes, about 35 minutes on a laptop CPU
```

## Results so far

All results are for 100 random scenes with 3 to 8 objects that were not used for tuning. Details per
object: [benchmarks/README.md](benchmarks/README.md).

**Grasping with ground-truth geometry (oracle).** Grasping with ground-truth geometry instead of camera images, which is the upper
bound for the full pipeline. An episode succeeds if the object is lifted at least 10 cm and held for
one second. **577 of 582 grasps succeeded (99.1 %, 95 %
interval 98.0 to 99.6 %).**

**Grasping from the depth image**, with the true object mask and simulated depth noise: **567 of 582
(97.4 %, 95.8 to 98.4 %)**. Median errors are 4.6 mm in position, 0.9 degrees in yaw and 1.5 mm in
height.

**Text to mask.** OWLv2 finds the object and SAM 2.1 outlines it, about 13 s per command on an
i5-7300HQ.

| Prompt | Correct object | 95 % interval | Mask IoU |
| --- | --- | --- | --- |
| category, "mug" | 548/582 (94.2 %) | 92.0 to 95.8 % | 0.95 |
| description, "yellow mug" | 542/582 (93.1 %) | 90.8 to 94.9 % | 0.95 |

Known weakness: only 52 % of prompts for objects that are not in the scene are refused. The others
return a look-alike, such as the hammer for "screwdriver".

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
