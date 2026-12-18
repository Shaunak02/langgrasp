# Decisions

Non-obvious choices and the reasons for them, newest last.

## 2026-12-18 (M0: tooling)

- **uv with a committed `uv.lock`.** `pyproject.toml` gives lower bounds, the lockfile fixes exact
  versions for Windows and Linux. The laptop, CI and Docker install the same packages, which
  matters because benchmark numbers can change with the simulator or model library version.
- **Python 3.12.** Current NumPy needs at least 3.12, and it is the version on the laptop.
- **Heavy packages are extras** (`perception`, `geometry`, `viz`). The simulator and its tests do
  not need PyTorch, so the basic install and CI stay fast. The extras are already in the lockfile:
  this showed early that Open3D, OpenCV, PyTorch and MuJoCo accept the same NumPy version.
- **CPU builds of PyTorch.** The laptop GPU (2 GB) is too small for the models, and the default
  Linux wheels download several GB of CUDA libraries.
- **One test renders RGB, depth and segmentation of a box with known size.** All three are inputs
  or ground truth for later stages. The test compares depth with the known distance in metres, so it
  also checks that depth is measured along the optical axis, as back-projection assumes.
- **Rendering is required on Linux CI and optional on Windows CI.** Linux uses EGL with Mesa
  software rendering. Hosted Windows runners have no suitable OpenGL driver, so the test is skipped
  there. `LANGGRASP_REQUIRE_GL=1` turns the skip into a failure, so a broken Linux setup is noticed.
- **Pre-commit runs ruff and mypy from the project environment**, not from separate hook
  repositories. Their versions are then defined only in `uv.lock`.
- **Unimplemented commands exit with code 1**, so a script cannot mistake a placeholder for success.
- **Docker is built in CI only**, because Docker is not installed on the laptop.
- **MIT licence** for the code. Robot and object models keep their own licences and are downloaded
  by a script, not committed.

## 2026-12-18 (M1: simulation and oracle grasping)

- **Oracle baseline first.** Grasping with ground-truth geometry measures the planner and controller
  alone. The gap between this number and the full pipeline is then the cost of perception.
- **The planner takes a point cloud, not an object pose.** The oracle passes points on the true
  surface, later stages pass points from the camera. Both use the same planner, so the comparison is
  fair.
- **Google Scanned Objects, converted to MJCF.** Realistic textures matter for the vision models, and
  the conversion includes convex collision parts. Many scans are wider than the 80 mm gripper
  opening, so they are scaled down (factors in `configs/objects.yaml`). Masses are set by hand because
  the source files assume solid objects, for example a 1.2 kg mug.
- **One object per category in a scene**, so that "the mug" has exactly one correct answer.
- **Grasp search instead of principal axes.** The planner tries 36 angles, 17 positions and 3 depths
  and scores width, distance from the centre and slant of the contact surfaces. Aligning with the
  main axis alone fails for a hammer, whose centre is next to its tall head, and for mugs with
  handles. The first version only looked for the narrowest width and chose the edge of cylinders.
- **Slanted contacts are penalised.** Squeezing a cone or wedge pushes it out of the hand. This one
  rule covers the bowl, the scissors and the edges of round objects without special cases.
- **The gripper closes with a fixed force of 20 N.** The original model is a soft spring that grips a
  screwdriver with under 2 N. Above roughly 40 N the simulated fingers are pushed through the thin
  wall of the bowl, which is a contact-model artefact, so more force is not better.
- **Gravity compensation is on for the arm**, as in the real Franka controller.
- **Straight descent from 40 cm.** A straight line in joint space is not straight in space: from a
  28 cm start the hand dipped to 14 cm on the way and knocked over a jar. Starting higher keeps the
  fingertips above all objects and avoids the need for a motion planner.
- **Both gripper orientations are tried.** Turning the hand by 180 degrees gives the same grasp, but
  joint limits often allow only one of the two.
- **Separate seeds for tuning and reporting.** Parameters were tuned on seeds 1000 to 1039, the
  published result uses seeds 0 to 99.
- **Wilson interval for success rates.** The usual normal approximation fails close to 100 %.
