# langgrasp

[![CI](https://github.com/Shaunak02/langgrasp/actions/workflows/ci.yml/badge.svg)](https://github.com/Shaunak02/langgrasp/actions/workflows/ci.yml)

A simulated robot arm picks up objects from typed commands. It understands "pick up the toy rhino" and
also "hand me something to drive a nail into the wall".

![Two successful and two failed episodes](docs/episodes.gif)

*Each clip starts with the camera image and the detected object. Top: two successes. Bottom: two typical
failures, a wrong object name from the language model and a grasp that fails on flat scissors.*

A robot that follows everyday commands has to solve three problems at once: understand what is meant,
find that object in a camera image, and grasp it without a model of it. This project connects
pretrained language and vision models with classic camera geometry and robot control, and measures on
hundreds of random scenes how often each part fails. Nothing was trained for it, and everything runs on a
laptop CPU.

## Results

100 random scenes with 3 to 8 objects and 50 cluttered scenes with 9 to 12 objects. None of them were
used for tuning. Every object is requested once per row. A grasp succeeds if the object is lifted at
least 10 cm and held for one second.

| | Normal | Cluttered |
| --- | --- | --- |
| Oracle: true object geometry, upper limit | 577/582 (99.1 %) | 498/534 (93.3 %) |
| Depth image with the true mask | 567/582 (97.4 %) | 494/534 (92.5 %) |
| **Direct: "pick up the mug"** | **524/582 (90.0 %)** | **429/534 (80.3 %)** |
| Direct: "pick up the yellow mug" | 516/582 (88.7 %) | 425/534 (79.6 %) |
| **Indirect: "hand me something to drink from"** | **471/582 (80.9 %)** | **378/534 (70.8 %)** |
| Indirect, without the language model | 188/582 (32.3 %) | 168/534 (31.5 %) |

The 95 % intervals are about ±2 to ±4 points. For indirect commands the real uncertainty is larger, about
70 to 90 % in normal scenes, because the test has only 28 different phrases.

Where the full pipeline fails:

| | Not found | Wrong object | Mask | 3D estimate | Grasp |
| --- | --- | --- | --- | --- | --- |
| Direct (category), normal, 58 failures | 16 | 18 | 17 | 7 | 0 |
| Direct (category), cluttered, 105 failures | 16 | 51 | 12 | 10 | 16 |
| Indirect, normal, 111 failures | 52 | 36 | 17 | 6 | 0 |
| Indirect, cluttered, 156 failures | 56 | 63 | 11 | 10 | 16 |

Finding the right object is the main problem, not grasping it. Results per object and per phrase, pose
errors, the effect of depth noise and all intervals are in [benchmarks/README.md](benchmarks/README.md).

## Pipeline

```mermaid
flowchart LR
    C[Command] -->|names the object| T[Object name]
    C -->|indirect| V["Language model<br>LFM3-VL-2B"]
    V --> T
    S[MuJoCo scene] --> I[RGB-D image]
    T --> M["2D mask<br>OWLv2 + SAM 2.1"]
    I --> M
    M --> P[Object point cloud]
    P --> G[Top-down grasp pose]
    G --> K[IK waypoints]
    K --> L[Lift and success check]
```

The simulator knows the true object poses and masks. The pipeline never uses them, they only judge the
result and trace each failure to a stage.

## Quick start

Needs [uv](https://docs.astral.sh/uv/) and Python 3.12. Runs on Windows and Linux, no GPU needed.

```
uv sync --extra viz --extra perception
uv run python assets/download.py
uv run langgrasp run --scene 12 --command "pick up the toy rhino" --video outputs/rhino.mp4
```

The vision models (about 800 MB) are downloaded on first use. On an i5-7300HQ, finding the object takes
about 13 s and the whole command with video about one minute.

More examples:

```
# Indirect command in a cluttered scene
uv run langgrasp run --scene 1 --scene-config configs/scene_clutter.yaml --command "hand me something to drive a nail into the wall"

uv run langgrasp scene --seed 12                    # camera image, depth and object masks
uv run langgrasp perceive --scene 12 --prompt bowl  # only find the object
uv run langgrasp run --scene 12 --object bowl       # grasp with ground truth, no models needed
uv run langgrasp benchmark --help                   # oracle, geometry, perception, pipeline
```

The first indirect command downloads the language model (3.6 GB, needs about 4 GB of free memory). It is
only loaded for requests that start like "something to ..." or "the thing ...", and adds about 20 s. For
others, such as "the king of the jungle", add `--reason`.

### Docker

```
docker build -t langgrasp --build-arg EXTRAS="--extra perception --extra viz" .
docker run --rm -v "$PWD/assets:/app/assets" --entrypoint python langgrasp assets/download.py
docker run --rm -v "$PWD/assets:/app/assets" -v "$PWD/outputs:/app/outputs" -v langgrasp-models:/root/.cache/huggingface langgrasp run --scene 12 --command "pick up the toy rhino" --video outputs/rhino.mp4
```

Without the build argument the image is smaller and contains only the simulation, for the `oracle` and
`geometry` benchmarks.

## Design decisions

The most important ones, all others are in [docs/decisions.md](docs/decisions.md):

- **The language model only names objects.** It turns "something to drink from" into "cup, glass, bottle",
  and the detector looks for these. Showing it the image made the choice worse and five times slower in
  a small test.
- **Direct commands skip the language model.** Simple rules are faster there and more reliable.
- **Failures are traced by replacing stages with ground truth**, one after the other, until the grasp
  succeeds. This needs no arbitrary limits for a "bad" mask or position.
- **Hidden sides are filled in down to the table**, because the camera sees only the front and top of an
  object.
- **Depth noise is on by default**, since rendered depth is perfect and would flatter the results.

## Limitations

- **Simulation only.** Contacts, lighting and depth noise are simplified, and the camera pose is known
  exactly.
- **15 object models**, scaled so that the gripper can hold them. Grasps are always from above, and objects
  never lie on top of each other.
- **Missing objects.** Only 52 % of prompts for objects that are not in the scene are refused. The others
  return a look-alike, such as the hammer for "screwdriver".
- **The language model does not see the scene.** For "something to wake me up in the morning" it names an
  alarm clock, even if there is only coffee on the table.
- **Weak objects:** the coffee jar is found in about half of the cases, and flat scissors are hard to grasp.

## Development

```
uv run pre-commit install
uv run pytest
```

On a Linux machine without a display, set `MUJOCO_GL=egl`. Changes are listed in
[CHANGELOG.md](CHANGELOG.md).

## Built with

- [MuJoCo](https://mujoco.org/), the Franka Panda model from
  [MuJoCo Menagerie](https://github.com/google-deepmind/mujoco_menagerie), and
  [mink](https://github.com/kevinzakka/mink) for inverse kinematics
- [Google Scanned Objects](https://research.google/blog/scanned-objects-by-google-research-a-dataset-of-3d-scanned-common-household-items/)
  (CC BY 4.0), also shown in the clips above
- [OWLv2](https://huggingface.co/google/owlv2-base-patch16-ensemble) for detection,
  [SAM 2.1](https://huggingface.co/facebook/sam2.1-hiera-tiny) for segmentation and
  [LFM3-VL-2B](https://huggingface.co/LiquidAI/LFM3-VL-2B) for indirect commands, run with
  [Transformers](https://github.com/huggingface/transformers)

## License

MIT for the code. The robot and object models have their own licences, see
[assets/README.md](assets/README.md).

The language model [LFM3-VL-2B](https://huggingface.co/LiquidAI/LFM3-VL-2B) is under the LFM Open License
v1.0, which limits commercial use to companies below 10 million USD annual revenue. It is downloaded on
first use, is not part of this repository and is not needed for direct commands.
