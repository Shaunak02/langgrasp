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

## 2026-12-19 (M2: text to mask)

- **Two models instead of one: a detector finds the object, SAM 2.1 outlines it.** The detector
  understands text but returns only boxes. SAM 2.1 does not understand text but gives accurate masks
  from a box. SAM 3 does both, but it has 860 million parameters, restricted access and its own
  licence, so it does not fit a laptop CPU or a project that anyone should be able to run.
- **OWLv2 rather than Grounding DINO.** On the same 10 tuning scenes OWLv2 found the right object for
  53 of 55 category prompts, Grounding DINO tiny for 44 of 55. OWLv2 encodes the image separately
  from the text, so many prompts cost about as much as one. Grounding DINO needs a full pass for
  each prompt. It stays available through `configs/perception_grounding_dino.yaml`.
- **Boxes centred outside the workspace are ignored.** For "silver duct tape" OWLv2 preferred the
  robot base. Camera pose and workspace are known, so this needs no ground truth. On the tuning
  scenes it raised this prompt from 1 to 9 of 10.
- **Low score threshold of 0.1.** A higher threshold refuses more commands for objects that are not
  there, but also refuses correct ones: on the tuning scenes, going from 0.1 to 0.3 raises the
  refusal rate from 52 to 86 %, but loses 13 (category) to 24 (description) percentage points of the
  correct answers.
  The score says how similar the best box is, not whether the object exists, so look-alikes score
  high.
- **Prompts for missing objects are part of the benchmark.** Without them the threshold would look
  useless and the best setting would be zero.
- **Correct object and mask quality are separate numbers.** Picking the wrong object and outlining
  the right one badly are different faults with different fixes.
- **Prompts were not tuned.** Each object has a category name and one description written before the
  first run, including the ones that work badly ("coffee jar").
- **Models are pinned to a commit**, like the meshes, so results can be reproduced.

## 2026-12-19 (M3: mask to 3D grasp)

- **Hidden sides are filled in down to the table.** The camera sees the front and top of an object.
  Every visible point is copied downwards to the table, because the upper rear edge is visible and
  objects rarely get narrower below it. On the tuning scenes this raised the grasp success from 159
  to 173 of 176, mainly for scissors and screwdrivers.
- **Position is the centre of the smallest enclosing rectangle, not the mean of the points.** The
  mean is pulled about 10 mm towards the camera, because only that side is visible. The rectangle
  depends on the outline and has a median error of about 5 mm.
- **Masks are eroded by one pixel.** Border pixels can belong to the background, and their depth would
  add points far from the object.
- **Points are averaged in 4 mm voxels.** About nine pixels fall into one voxel on a horizontal
  surface, which reduces noise and gives near and far objects a similar point density.
- **Simulated depth noise is on by default.** Rendered depth is perfect and would make the results look
  better than they can be. The model is simple: real sensors also have correlated errors, holes and
  problems with shiny surfaces.
- **True masks in this benchmark.** It shows what 3D estimation costs on its own: 97.4 % compared with
  99.1 % for the oracle on the same scenes.
- **Yaw is reported but not used for grasping.** The planner searches the angle on the points, which
  also works for objects without a clear long side.
- **NumPy and OpenCV instead of Open3D.** The point cloud steps are a few lines each, Open3D would add a
  large dependency for them.
- **No camera calibration.** Intrinsics and pose are known exactly in the simulation. On a real robot
  this step would be needed, and its error would add to the position error.

## 2026-12-19 (M4: full pipeline)

- **Failures are traced by replacing stages with ground truth.** The alternative, fixed limits such as
  "a position error above 20 mm is a 3D failure", needs arbitrary numbers. In M3 the failed grasps
  had the same position error as the successful ones, so such limits would have been misleading.
- **The first broken stage gets the blame.** If the wrong object is selected, the grasp is not attempted
  and the episode counts as "wrong object". Lifting the wrong object well is not a partial success.
- **Direct commands are parsed with rules.** Removing the verb, politeness and article is enough for
  "could you get the green mug?". It is instant and predictable, and a language model is only added
  where rules cannot work: commands that do not name the object.
- **Ground truth only judges.** `pipeline.py` receives the image, depth, mask and camera
  parameters, nothing else.
- **The grasps run in two worker processes** next to the vision models, and the result file is
  written after every scene, because the benchmark takes about an hour.
- **Weaknesses found on the test scenes are reported, not tuned away.** The masks of the scissors are
  slightly too large. Fixing this with the test scenes in view would make the result too optimistic.

## 2026-12-19 (M5: indirect commands and clutter)

- **The language model names objects, the detector finds them.** The model answers "what could you drink
  from?" and the detector answers "where is a cup?". Each does what it is good at, and the names can
  be read when something goes wrong.
- **The model does not see the image.** This was not the original plan, which was to let it choose between
  candidate objects. On the tuning scenes the image lowered the correct choices from 60 to 52 of 68 and
  took five times as long. The cost is that the model cannot use the scene: it names an alarm clock
  when there is only coffee on the table.
- **Up to three names, the first confident one wins.** The model lists the most likely object first. Taking
  the best score instead ignores that order and was worse (141 compared with 148 of 164).
- **Only indirect requests go to the model.** Direct names got worse when they passed through it: "red and
  black flashlight" became "red, black". A simple rule decides: requests that start with "something" or
  "the thing", "the animal" and similar. It recognizes 20 of
  the 28 benchmark phrases. The others, such as "the king of the jungle", need `--reason`. The
  benchmark always uses the model for indirect requests, so it does not measure mistakes of this rule.
- **LFM3-VL-2B instead of Qwen3.5-2B.** In short trials the Qwen model gave weaker names ("a cat" for sealing
  a box) and needed 110 s for a question with an image. The comparison was small and not a
  full benchmark. LFM3 has a more restrictive licence, which is stated in the README.
- **16-bit weights with a custom linear layer.** The laptop has too little memory for 32-bit weights next to
  everything else, and no 16-bit instructions. Single tokens are multiplied in 16 bit, longer inputs are
  expanded to 32 bit first. 8-bit quantisation of weights and activations damaged the answers, and
  with weights only it was slower.
- **No code from the model repository.** The automatic loader wanted to run downloaded code. The library
  contains the same classes, so the processor is built from those.
- **The language model is freed before the vision models are loaded**, so both fit into memory.
- **The detector alone is the baseline** for indirect requests. Without it, it would not be clear whether the
  language model is worth 3.6 GB. It is: 81 % instead of 32 %.
- **Clutter means more objects and smaller gaps, not piles.** The planner only knows top-down grasps of
  objects standing on the table. No setting was changed, so the difference shows the effect of clutter.
- **Results are also listed per phrase.** With 28 phrases and a deterministic model, a few bad answers decide
  the total. Phrases with bad answers stayed in and the instruction was not changed afterwards.

## 2026-12-20 (M6: release 0.1)

- **The README shows failures next to successes.** All four clips are episodes from the benchmark scenes,
  one for each typical case.
- **The default Docker image has no vision models.** It is enough for the simulation and the tests and stays
  small. A build argument adds PyTorch and the model libraries. Model weights and meshes are never part
  of the image, partly because of their licences.
- **`rerun-sdk` was removed.** It was planned for visualisation, but the videos were sufficient.
