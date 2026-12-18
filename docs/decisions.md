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
