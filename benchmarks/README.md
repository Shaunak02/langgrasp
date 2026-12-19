# Benchmarks

Unless noted otherwise, all benchmarks use the same 100 scenes (seeds 0 to 99, 582 objects). Each one replaces less of the
pipeline with ground truth than the one before:

| Benchmark | Object choice and mask | 3D geometry | Success |
| --- | --- | --- | --- |
| [Oracle](#oracle-grasping-with-ground-truth-geometry) | true | true | 577/582 (99.1 %) |
| [Geometry](#geometry-grasping-from-the-depth-image) | true | depth image | 567/582 (97.4 %) |
| [Full pipeline](#full-pipeline-from-command-to-lifted-object), category | from text | depth image | 524/582 (90.0 %) |
| Full pipeline, description | from text | depth image | 516/582 (88.7 %) |
| [Full pipeline, indirect](#indirect-commands) | from text, with language model | depth image | 471/582 (80.9 %) |

[Cluttered scenes](#cluttered-scenes) have their own section.

## Full pipeline: from command to lifted object

Two commands per object, for example "pick up the mug" and "hand me the yellow mug, please". Nothing in
the pipeline uses ground truth, it is only used to judge the result. Every failure is assigned to one
stage by repeating the episode with ground truth for more and more stages:

- **Not found:** the score of the detector was below the threshold.
- **Wrong object:** the mask covers another object or the background. The grasp is not attempted.
- **Mask:** fails with the predicted mask, succeeds with the true mask.
- **Geometry:** fails with the true mask, succeeds with the true object surface.
- **Grasp:** fails even with ground truth.

| Object | Command | Success | Rate | 95 % interval | Not found | Wrong object | Mask | Geometry | Grasp |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bowl | category | 40/40 | 100.0% | 91.2% to 100.0% | - | - | - | - | - |
| bowl | description | 40/40 | 100.0% | 91.2% to 100.0% | - | - | - | - | - |
| can_opener | category | 32/34 | 94.1% | 80.9% to 98.4% | - | - | - | 2 | - |
| can_opener | description | 32/34 | 94.1% | 80.9% to 98.4% | - | - | - | 2 | - |
| coffee_jar | category | 22/41 | 53.7% | 38.8% to 67.9% | 12 | 7 | - | - | - |
| coffee_jar | description | 22/41 | 53.7% | 38.8% to 67.9% | 18 | 1 | - | - | - |
| flashlight | category | 37/40 | 92.5% | 80.1% to 97.4% | - | 2 | 1 | - | - |
| flashlight | description | 37/40 | 92.5% | 80.1% to 97.4% | - | - | 3 | - | - |
| green_mug | category | 15/16 | 93.8% | 71.7% to 98.9% | - | - | 1 | - | - |
| green_mug | description | 15/16 | 93.8% | 71.7% to 98.9% | - | - | 1 | - | - |
| hammer | category | 46/47 | 97.9% | 88.9% to 99.6% | - | 1 | - | - | - |
| hammer | description | 47/47 | 100.0% | 92.4% to 100.0% | - | - | - | - | - |
| pill_bottle | category | 42/44 | 95.5% | 84.9% to 98.7% | - | - | 1 | 1 | - |
| pill_bottle | description | 42/44 | 95.5% | 84.9% to 98.7% | - | - | 1 | 1 | - |
| scissors | category | 40/55 | 72.7% | 59.8% to 82.7% | - | - | 12 | 3 | - |
| scissors | description | 40/55 | 72.7% | 59.8% to 82.7% | - | - | 12 | 3 | - |
| screwdriver | category | 36/40 | 90.0% | 77.0% to 96.0% | - | 2 | 2 | - | - |
| screwdriver | description | 36/40 | 90.0% | 77.0% to 96.0% | - | 2 | 2 | - | - |
| tape | category | 33/34 | 97.1% | 85.1% to 99.5% | - | - | - | 1 | - |
| tape | description | 33/34 | 97.1% | 85.1% to 99.5% | - | - | - | 1 | - |
| toy_dinosaur | category | 38/42 | 90.5% | 77.9% to 96.2% | - | 4 | - | - | - |
| toy_dinosaur | description | 37/42 | 88.1% | 75.0% to 94.8% | - | 5 | - | - | - |
| toy_lion | category | 40/40 | 100.0% | 91.2% to 100.0% | - | - | - | - | - |
| toy_lion | description | 40/40 | 100.0% | 91.2% to 100.0% | - | - | - | - | - |
| toy_rhino | category | 45/47 | 95.7% | 85.8% to 98.8% | - | 2 | - | - | - |
| toy_rhino | description | 44/47 | 93.6% | 82.8% to 97.8% | - | 3 | - | - | - |
| toy_truck | category | 34/38 | 89.5% | 75.9% to 95.8% | 4 | - | - | - | - |
| toy_truck | description | 27/38 | 71.0% | 55.2% to 83.0% | 11 | - | - | - | - |
| yellow_mug | category | 24/24 | 100.0% | 86.2% to 100.0% | - | - | - | - | - |
| yellow_mug | description | 24/24 | 100.0% | 86.2% to 100.0% | - | - | - | - | - |
| **all** | category | 524/582 | 90.0% | 87.3% to 92.2% | 16 | 18 | 17 | 7 | - |
| **all** | description | 516/582 | 88.7% | 85.8% to 91.0% | 29 | 11 | 19 | 7 | - |

What limits the pipeline:

- **Choosing the object** causes 34 of 58 failures for category commands and 40 of 66 for descriptions.
  Once the right object is found, 1040 of 1090 grasps succeed (95.4 %).
- **Scissors** cause 12 of the 17 mask failures (category). The predicted masks extend one or two
  pixels over the edge on the shaded side and fill part of the finger holes. This hardly matters for
  tall objects, but scissors are less than 15 mm high.
- The stage labels are not exact for borderline grasps, where any small change can decide the result: 12
  episodes succeeded with the predicted mask although the same grasp with the true mask failed.
- Both commands for an object often give the same mask, so the two rows are not independent.

Reproduce with `uv run langgrasp benchmark pipeline` (about one hour on an i5-7300HQ). It includes the
indirect commands below, `--no-indirect` skips them.

## Indirect commands

Commands that do not name the object, such as "hand me something to drink from". The language model
(LFM3-VL-2B) turns the request into up to three object names, without seeing the image. The detector
then uses the first name with a score above the threshold. "Rules only" gives the request to the detector
as it is.

| Command | Right object | Success | 95 % interval | Not found | Wrong object | Mask | Geometry |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Direct, category | 548/582 | 524/582 (90.0 %) | 87.3 to 92.2 % | 16 | 18 | 17 | 7 |
| Indirect, language model | 494/582 | 471/582 (80.9 %) | 77.5 to 83.9 % | 52 | 36 | 17 | 6 |
| Indirect, rules only | 203/582 | 188/582 (32.3 %) | 28.6 to 36.2 % | 236 | 143 | 15 | - |

**These intervals are too narrow for new requests.** There are only 28 different phrases, two per object
(the mugs share theirs), and the model always gives the same answer to the same phrase. Resampling
whole phrases instead of episodes gives 70 to 90 % for the language model. The phrases were written
for this project before any model was tried on them, and the same phrases were used on the tuning
scenes. Only the scenes are new here.

The benchmark always sends these requests to the language model. `langgrasp run` decides by the first words
and recognizes 20 of the 28 phrases, the others need `--reason`.

Every phrase, worst first:

| Request | Object | Names from the model | Normal | Cluttered |
| --- | --- | --- | --- | --- |
| something to wake me up in the morning | coffee_jar | alarm clock, phone ring | 0/22 | 0/23 |
| the thing with caffeine in it | coffee_jar | coffee, tea | 1/19 | 0/20 |
| the big safari animal that is not a cat | toy_rhino | lion, elephant, zebra | 11/27 | 2/22 |
| the vehicle that is sent when a house burns | toy_truck | fire truck, fire engine | 10/23 | 9/26 |
| the toy with wheels | toy_truck | car, truck, bike | 10/15 | 1/8 |
| something to trim a thread | scissors | scissors, shears | 18/29 | 14/23 |
| something to cut paper with | scissors | scissors, knife | 22/26 | 14/21 |
| something to take for my health | pill_bottle | vitamin, fruit, vegetable | 15/17 | 10/15 |
| something to see in the dark | flashlight | lantern, flashlight | 20/22 | 12/18 |
| something to take the screws out of a battery cover | screwdriver | screwdriver, pruner | 15/17 | 14/19 |
| something to take the lid off a tin of tomatoes | can_opener | can opener, scissors | 17/18 | 15/20 |
| something to open a tin of beans | can_opener | can opener, knife | 15/16 | 10/13 |
| something to use during a power cut | flashlight | flashlight, battery, charger | 17/18 | 16/20 |
| the heavy African animal that poachers hunt for its horn | toy_rhino | rhino, elephant (specifically the african elephant) | 18/20 | 16/19 |
| the prehistoric creature | toy_dinosaur | t-rex, tyrannosaurus | 17/20 | 20/22 |
| my daily supplements | pill_bottle | vitamin, mineral, supplement | 25/27 | 20/24 |
| something sticky to wrap a parcel | tape | tape, string, plastic wrap | 20/21 | 17/20 |
| something to tighten a loose screw | screwdriver | screwdriver, wrench | 21/23 | 13/14 |
| the big cat with a mane | toy_lion | lion | 20/20 | 15/18 |
| something to drive a nail into the wall | hammer | hammer, screwdriver | 16/17 | 21/23 |
| something to seal a cardboard box | tape | tape, zip tie | 13/13 | 12/14 |
| something to serve soup in | bowl | bowl, cup | 24/24 | 22/24 |
| something to eat cereal from | bowl | bowl, cup | 16/16 | 15/16 |
| the animal that died out millions of years ago | toy_dinosaur | dinosaur, mammoth | 21/22 | 12/12 |
| the king of the jungle | toy_lion | tiger, lion | 20/20 | 21/22 |
| something to drink from | both mugs | cup, glass, bottle | 24/25 | 18/18 |
| something to knock two wooden boards together | hammer | hammer, mallet | 30/30 | 17/18 |
| something to pour hot tea into | both mugs | mug, cup | 15/15 | 22/22 |

- **Three objects cause almost the whole loss.** Without coffee jar, toy truck and toy rhino, indirect
  commands reach 421/456 and category commands 423/456.
- **Wrong names:** "something to wake me up in the morning" gives an alarm clock, and "the big safari animal
  that is not a cat" gives a lion first. The model ignores the "not".
- **Good names, weak detector:** "fire truck" is correct, but its score is often below the threshold.
- **A flawed phrase:** the jar is labelled decaf, so "the thing with caffeine in it" is not quite fair.
- When both names lead to the same mask, direct and indirect episodes are identical, so the rows are not
  independent.

One request takes 6.2 s on an i5-7300HQ (median of 10, 4.3 to 8.2 s), plus 14 s to load the model. The
process uses about 4.3 GB of memory.

### Choice of the method

Seeds 1000 to 1014 (tuning scenes), 164 indirect requests. The table counts how often the right object
is selected, without grasping:

| Method | Right object |
| --- | --- |
| Detector alone | 86/164 |
| Names from the model, best score wins | 141/164 |
| Names from the model, only the first | 144/164 |
| Names from the model, first above the threshold | 148/164 |

Showing the image to the model made it worse: 52 instead of 60 of the first 68 requests (seeds 1000 to
1005), at 27 s instead of 5 s per request. This was not repeated on cluttered scenes.

## Cluttered scenes

50 scenes (seeds 0 to 49, 534 objects) with 9 to 12 objects and gaps down to 1 cm, instead of 3 to 8
objects and 4 cm (`configs/scene_clutter.yaml`). No setting was changed for clutter.

| | Normal | Cluttered | 95 % interval, cluttered |
| --- | --- | --- | --- |
| Oracle | 577/582 (99.1 %) | 498/534 (93.3 %) | 90.8 to 95.1 % |
| Depth image with the true mask | 567/582 (97.4 %) | 494/534 (92.5 %) | 90.0 to 94.5 % |
| Full pipeline, category | 524/582 (90.0 %) | 429/534 (80.3 %) | 76.8 to 83.5 % |
| Full pipeline, description | 516/582 (88.7 %) | 425/534 (79.6 %) | 76.0 to 82.8 % |
| Full pipeline, indirect | 471/582 (80.9 %) | 378/534 (70.8 %) | 66.8 to 74.5 % |
| Full pipeline, indirect, rules only | 188/582 (32.3 %) | 168/534 (31.5 %) | 27.7 to 35.5 % |

Failures in cluttered scenes:

| Command | Not found | Wrong object | Mask | Geometry | Grasp |
| --- | --- | --- | --- | --- | --- |
| category | 16 | 51 | 12 | 10 | 16 |
| description | 32 | 37 | 15 | 10 | 15 |
| indirect | 56 | 63 | 11 | 10 | 16 |

- **More look-alikes.** "Wrong object" grows from 3 % to 10 % of the category commands. The most common
  mistakes are the pill bottle for the coffee jar (16) and the can opener for the flashlight (7).
- **Less room for the fingers.** Even the oracle drops by 6 points. In 19 of its 36 failures there is no
  collision-free grasp. Scissors are hit hardest (28 of 44 succeed).
- **Clutter costs all commands about the same**, 9 to 10 points, so the language model does not make it
  worse. It has no reason to, because it does not see the scene.
- Objects never lie on top of each other. Real clutter is harder.

Reproduce with `--scene-config configs/scene_clutter.yaml --scenes 50`, for the benchmarks `oracle`,
`geometry` and `pipeline`.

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
