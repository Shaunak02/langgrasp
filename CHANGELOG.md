# Changelog

## 0.1.0 (2026-12-20)

First release.

- Seeded tabletop scenes in MuJoCo with a Franka Panda arm, 15 scanned objects and an RGB-D camera
- Direct commands: text to mask with OWLv2 and SAM 2.1
- Indirect commands: object names from LFM3-VL-2B
- Grasp planning from a noisy depth image, with inverse kinematics and a success check
- Benchmarks with 100 normal and 50 cluttered scenes that trace every failure to one stage
- Command line interface, videos, Docker image, CI on Windows and Linux

Success rates in normal and cluttered scenes: 90.0 % and 80.3 % for direct commands, 80.9 % and 70.8 % for
indirect commands.
