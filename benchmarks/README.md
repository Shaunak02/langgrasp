# Benchmarks

## Oracle: grasping with ground-truth geometry

100 scenes (seeds 0 to 99), 3 to 8 objects each, every object is grasped once from the same start
state. The grasp planner gets points on the true object surfaces, so perception errors are excluded.
The planner and controller were tuned on other scenes (seeds 1000 to 1039).

Success: the object is lifted at least 10 cm and stays there for one second. Intervals are 95 %
Wilson intervals. They treat episodes as independent, although episodes of one scene share a layout.

| Object | Success | Rate | 95 % interval | Failures |
| --- | --- | --- | --- | --- |
| bowl | 40/40 | 100.0% | 91.2% to 100.0% | - |
| can_opener | 34/34 | 100.0% | 89.8% to 100.0% | - |
| coffee_jar | 41/41 | 100.0% | 91.4% to 100.0% | - |
| flashlight | 40/40 | 100.0% | 91.2% to 100.0% | - |
| green_mug | 16/16 | 100.0% | 80.6% to 100.0% | - |
| hammer | 44/47 | 93.6% | 82.8% to 97.8% | 3 unreachable |
| pill_bottle | 44/44 | 100.0% | 92.0% to 100.0% | - |
| scissors | 53/55 | 96.4% | 87.7% to 99.0% | 1 no_grasp, 1 not_lifted |
| screwdriver | 40/40 | 100.0% | 91.2% to 100.0% | - |
| tape | 34/34 | 100.0% | 89.8% to 100.0% | - |
| toy_dinosaur | 42/42 | 100.0% | 91.6% to 100.0% | - |
| toy_lion | 40/40 | 100.0% | 91.2% to 100.0% | - |
| toy_rhino | 47/47 | 100.0% | 92.4% to 100.0% | - |
| toy_truck | 38/38 | 100.0% | 90.8% to 100.0% | - |
| yellow_mug | 24/24 | 100.0% | 86.2% to 100.0% | - |
| **all** | 577/582 | 99.1% | 98.0% to 99.6% | 1 no_grasp, 1 not_lifted, 3 unreachable |

- `unreachable`: none of the ten best grasps can be reached within the joint limits.
- `no_grasp`: the planner found no collision-free grasp.
- `not_lifted`: the object was missed or slipped.

Reproduce with `uv run langgrasp benchmark --scenes 100 --out benchmarks/results/oracle.json`.
