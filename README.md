# langgrasp

Language-guided robot grasping in simulation. Given a command such as "pick up the mug", a
simulated Franka Panda arm finds the object with open-vocabulary vision models, locates it in 3D
from an RGB-D camera and grasps it.

**Status:** early development. Direct commands ("pick up the mug") and indirect ones ("something to drink
from") work from text to lifted object, also in cluttered scenes. Release v0.1 is next.

## Pipeline

```mermaid
flowchart LR
    C[Command] -->|names the object| T[Object name]
    C -->|indirect| V[Language model]
    V --> T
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
uv sync --extra viz --extra perception
uv run python assets/download.py
uv run langgrasp run --scene 12 --command "pick up the toy rhino" --video outputs/rhino.mp4
```

The vision models (about 800 MB) are downloaded on first use. One command takes about 13 s on a laptop
CPU, plus the simulation.

Other commands:

```
uv run langgrasp scene --seed 12                    # camera image, depth and object masks
uv run langgrasp perceive --scene 12 --prompt bowl  # only find the object
uv run langgrasp run --scene 1001 --command "hand me something to drive a nail into the wall"
uv run langgrasp run --scene 12 --object bowl       # grasp with ground truth, no models needed
uv run langgrasp scene --seed 12 --scene-config configs/scene_clutter.yaml
uv run langgrasp benchmark --help                   # oracle, geometry, perception, pipeline
```

The first indirect command downloads the language model (3.6 GB, needs about 4 GB of free memory). It is
only loaded for requests that start like "something to ..." or "the thing ...", and adds about 20 s. For
others, such as "the king of the jungle", add `--reason`.

## Results so far

100 random scenes with 3 to 8 objects that were not used for tuning, every object once per row. A
grasp succeeds if the object is lifted at least 10 cm and held for one second.

| | Success | 95 % interval |
| --- | --- | --- |
| Oracle: true object geometry | 577/582 (99.1 %) | 98.0 to 99.6 % |
| Depth image with the true mask | 567/582 (97.4 %) | 95.8 to 98.4 % |
| **Full pipeline, "pick up the mug"** | **524/582 (90.0 %)** | 87.3 to 92.2 % |
| **Full pipeline, "pick up the yellow mug"** | **516/582 (88.7 %)** | 85.8 to 91.0 % |
| **Full pipeline, "hand me something to drink from"** | **471/582 (80.9 %)** | 77.5 to 83.9 % |
| The same without the language model | 188/582 (32.3 %) | 28.6 to 36.2 % |

In 50 cluttered scenes with 9 to 12 objects:

| | Success | 95 % interval |
| --- | --- | --- |
| Oracle | 498/534 (93.3 %) | 90.8 to 95.1 % |
| Full pipeline, direct (category) | 429/534 (80.3 %) | 76.8 to 83.5 % |
| Full pipeline, indirect | 378/534 (70.8 %) | 66.8 to 74.5 % |

The indirect results rest on only 28 different phrases. For new phrases the uncertainty is much larger,
about 70 to 90 % in normal scenes.

Where the full pipeline fails (category commands, normal scenes, 58 failures): object not found 16, wrong object 18,
mask not accurate enough 17, 3D estimate 7, grasp itself 0. Details, pose errors and the effect of
depth noise: [benchmarks/README.md](benchmarks/README.md).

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

The language model [LFM3-VL-2B](https://huggingface.co/LiquidAI/LFM3-VL-2B) is under the LFM Open License
v1.0, which limits commercial use to companies below 10 million USD annual revenue. It is downloaded on
first use, is not part of this repository and is not needed for direct commands.
