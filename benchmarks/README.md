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

Reproduce with `uv run langgrasp benchmark oracle --scenes 100 --out benchmarks/results/oracle.json`.

## Geometry: grasping from the depth image

Same 100 scenes as the oracle. The planner gets points computed from the noisy depth image and the true
object mask, so the only new error source is 3D estimation. Depth noise: 1.5 mm standard deviation
at 1 m, growing with the squared distance, independent for every pixel.

| Object | Success | Rate | 95 % interval | Failures |
| --- | --- | --- | --- | --- |
| bowl | 40/40 | 100.0% | 91.2% to 100.0% | - |
| can_opener | 32/34 | 94.1% | 80.9% to 98.4% | 2 not_lifted |
| coffee_jar | 39/41 | 95.1% | 83.9% to 98.7% | 2 not_lifted |
| flashlight | 40/40 | 100.0% | 91.2% to 100.0% | - |
| green_mug | 16/16 | 100.0% | 80.6% to 100.0% | - |
| hammer | 47/47 | 100.0% | 92.4% to 100.0% | - |
| pill_bottle | 42/44 | 95.5% | 84.9% to 98.7% | 2 not_lifted |
| scissors | 47/55 | 85.5% | 73.8% to 92.4% | 2 dropped, 6 not_lifted |
| screwdriver | 40/40 | 100.0% | 91.2% to 100.0% | - |
| tape | 33/34 | 97.1% | 85.1% to 99.5% | 1 not_lifted |
| toy_dinosaur | 42/42 | 100.0% | 91.6% to 100.0% | - |
| toy_lion | 40/40 | 100.0% | 91.2% to 100.0% | - |
| toy_rhino | 47/47 | 100.0% | 92.4% to 100.0% | - |
| toy_truck | 38/38 | 100.0% | 90.8% to 100.0% | - |
| yellow_mug | 24/24 | 100.0% | 86.2% to 100.0% | - |
| **all** | 567/582 | 97.4% | 95.8% to 98.4% | 2 dropped, 13 not_lifted |

All 15 failed objects were grasped successfully by the oracle. Their position error is about the same as for
successful grasps (median 4.7 and 4.6 mm), so they are not caused by a wrong position. Eight are
scissors, which are less than 15 mm high and leave little room for errors in the contact surfaces.

### Pose errors (median / 95th percentile)

Position is the centre of the smallest rectangle around the object seen from above, yaw is its long
side. Both are computed in the same way from the camera points and from the true surface. Yaw is only
given for objects at least 1.3 times longer than wide.

| Object | Position (mm) | Yaw (deg) | Height (mm) |
| --- | --- | --- | --- |
| bowl | 1.2 / 1.9 | - | 1.5 / 2.7 |
| can_opener | 5.8 / 18.0 | 4.1 / 19.5 | 0.5 / 1.2 |
| coffee_jar | 6.0 / 6.9 | - | 1.7 / 2.4 |
| flashlight | 4.2 / 5.2 | - | 1.3 / 1.9 |
| green_mug | 2.9 / 8.6 | - | 1.9 / 2.5 |
| hammer | 8.0 / 13.6 | 0.5 / 8.9 | 1.1 / 2.0 |
| pill_bottle | 7.8 / 8.8 | - | 1.7 / 2.4 |
| scissors | 2.5 / 5.0 | 0.3 / 1.0 | 2.5 / 3.1 |
| screwdriver | 4.3 / 7.3 | 1.5 / 5.5 | 1.2 / 2.3 |
| tape | 2.6 / 3.6 | - | 3.1 / 3.8 |
| toy_dinosaur | 4.0 / 10.8 | 0.9 / 2.2 | 3.2 / 3.8 |
| toy_lion | 5.2 / 10.1 | 1.0 / 8.7 | 0.1 / 2.3 |
| toy_rhino | 5.5 / 8.6 | 1.4 / 3.7 | 1.4 / 2.2 |
| toy_truck | 11.6 / 15.1 | 1.8 / 22.9 | 0.7 / 1.2 |
| yellow_mug | 4.6 / 9.3 | - | 1.7 / 2.6 |
| **all** | 4.6 / 13.1 | 0.9 / 17.1 | 1.5 / 3.4 |

Large yaw errors come from objects whose outline is not a clear rectangle (can opener, toy truck): a few
missing points can turn the smallest rectangle. The planner does not use this yaw, it searches the
gripper angle on the points directly.

### Effect of depth noise

First 50 scenes (289 grasps):

| Noise at 1 m | Success | Position (mm) | Height (mm) |
| --- | --- | --- | --- |
| 0 | 284/289 (98.3 %) | 4.6 | 0.1 |
| 1.5 mm (default) | 283/289 (97.9 %) | 4.8 | 1.5 |
| 5 mm | 213/289 (73.7 %) | 5.6 | 7.4 |
| 10 mm | 138/289 (47.8 %) | 6.6 | 16.4 |

Position hardly suffers, because noise averages out over many pixels. The height comes from the highest
point, which noise always moves up. The gripper then stops too high, or finds no grasp.

Reproduce with `uv run langgrasp benchmark geometry`, and `--scenes 50 --noise 0.005` for the sweep.

## Perception: from text to the mask of the right object

Same 100 scenes (seeds 0 to 99). Each object is searched with its category and with a description.
In addition, every category that is missing from a scene is used as a prompt that should be refused.
Detector and threshold were chosen on seeds 1000 to 1029.

- **Correct:** the mask overlaps best with the requested object, and the score is at least 0.1.
- **Wrong:** the mask covers another object or the background.
- **Not found:** the score is below the threshold.
- **Mask IoU:** overlap with the true visible pixels, averaged over the correct cases.

| Object | Prompt | Correct | Rate | 95 % interval | Wrong | Not found | Mask IoU |
| --- | --- | --- | --- | --- | --- | --- | --- |
| bowl | bowl | 40/40 | 100.0% | 91.2% to 100.0% | 0 | 0 | 0.98 |
| bowl | small yellow bowl | 40/40 | 100.0% | 91.2% to 100.0% | 0 | 0 | 0.98 |
| can_opener | can opener | 34/34 | 100.0% | 89.8% to 100.0% | 0 | 0 | 0.95 |
| can_opener | black can opener | 34/34 | 100.0% | 89.8% to 100.0% | 0 | 0 | 0.95 |
| coffee_jar | coffee jar | 22/41 | 53.7% | 38.8% to 67.9% | 7 | 12 | 0.99 |
| coffee_jar | jar of instant coffee | 22/41 | 53.7% | 38.8% to 67.9% | 1 | 18 | 0.99 |
| flashlight | flashlight | 38/40 | 95.0% | 83.5% to 98.6% | 2 | 0 | 0.96 |
| flashlight | red and black flashlight | 40/40 | 100.0% | 91.2% to 100.0% | 0 | 0 | 0.95 |
| green_mug | mug | 16/16 | 100.0% | 80.6% to 100.0% | 0 | 0 | 0.98 |
| green_mug | green mug | 16/16 | 100.0% | 80.6% to 100.0% | 0 | 0 | 0.98 |
| hammer | hammer | 46/47 | 97.9% | 88.9% to 99.6% | 1 | 0 | 0.97 |
| hammer | black rubber mallet | 47/47 | 100.0% | 92.4% to 100.0% | 0 | 0 | 0.97 |
| pill_bottle | pill bottle | 44/44 | 100.0% | 92.0% to 100.0% | 0 | 0 | 0.99 |
| pill_bottle | white medicine bottle | 44/44 | 100.0% | 92.0% to 100.0% | 0 | 0 | 0.99 |
| scissors | scissors | 55/55 | 100.0% | 93.5% to 100.0% | 0 | 0 | 0.86 |
| scissors | pair of red scissors | 55/55 | 100.0% | 93.5% to 100.0% | 0 | 0 | 0.86 |
| screwdriver | screwdriver | 38/40 | 95.0% | 83.5% to 98.6% | 2 | 0 | 0.89 |
| screwdriver | screwdriver with a blue handle | 38/40 | 95.0% | 83.5% to 98.6% | 2 | 0 | 0.89 |
| tape | roll of tape | 34/34 | 100.0% | 89.8% to 100.0% | 0 | 0 | 0.94 |
| tape | silver duct tape | 34/34 | 100.0% | 89.8% to 100.0% | 0 | 0 | 0.94 |
| toy_dinosaur | toy dinosaur | 38/42 | 90.5% | 77.9% to 96.2% | 4 | 0 | 0.95 |
| toy_dinosaur | triceratops figurine | 37/42 | 88.1% | 75.0% to 94.8% | 5 | 0 | 0.95 |
| toy_lion | toy lion | 40/40 | 100.0% | 91.2% to 100.0% | 0 | 0 | 0.92 |
| toy_lion | lion figurine | 40/40 | 100.0% | 91.2% to 100.0% | 0 | 0 | 0.92 |
| toy_rhino | toy rhino | 45/47 | 95.7% | 85.8% to 98.8% | 2 | 0 | 0.96 |
| toy_rhino | grey rhinoceros figurine | 44/47 | 93.6% | 82.8% to 97.8% | 3 | 0 | 0.96 |
| toy_truck | toy truck | 34/38 | 89.5% | 75.9% to 95.8% | 0 | 4 | 0.95 |
| toy_truck | red toy fire truck | 27/38 | 71.0% | 55.2% to 83.0% | 0 | 11 | 0.97 |
| yellow_mug | mug | 24/24 | 100.0% | 86.2% to 100.0% | 0 | 0 | 0.98 |
| yellow_mug | yellow mug | 24/24 | 100.0% | 86.2% to 100.0% | 0 | 0 | 0.98 |
| **all** | category | 548/582 | 94.2% | 92.0% to 95.8% | 18 | 16 | 0.95 |
| **all** | description | 542/582 | 93.1% | 90.8% to 94.9% | 11 | 29 | 0.95 |

Prompts for missing objects refused: 429/818 (52.4%)

Time for one prompt on an i5-7300HQ (median of 10): 10.46 s for
detection and 2.92 s for segmentation, without loading the models.

What goes wrong:

- **Coffee jar (54 %).** With a pill bottle in the scene it is found in 5 of 15 cases, otherwise in 17
  of 26. The model sees a dark container with a label and gives a low score, or prefers the bottle.
- **Toy truck (71 % as "red toy fire truck").** The right object is selected, but often with a score
  below the threshold.
- **Toy animals** are confused with each other.
- **Missing objects.** The score measures similarity, not presence. "Screwdriver" returns the hammer
  in 32 scenes without a screwdriver.

Reproduce with `uv run langgrasp benchmark perception --out benchmarks/results/perception.json`.

### Choice of the detector

Seeds 1000 to 1009 (tuning scenes), two prompts for missing objects per scene:

| Detector | Category | Description | Missing objects refused | Time per prompt |
| --- | --- | --- | --- | --- |
| OWLv2 base, threshold 0.1 | 53/55 | 52/55 | 9/20 | 10.9 s |
| Grounding DINO tiny, threshold 0.3 | 44/55 | 48/55 | 2/20 | 12.4 s |

OWLv2 encodes the image once for any number of prompts, Grounding DINO once per prompt.
