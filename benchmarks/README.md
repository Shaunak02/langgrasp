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
