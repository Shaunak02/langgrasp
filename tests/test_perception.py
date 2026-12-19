import os

import numpy as np
import pytest

from langgrasp.config import SceneConfig, load_perception_config
from langgrasp.eval.perception import (
    Query,
    mask_iou,
    match_object,
    rejection,
    run_perception,
    summarize,
)
from langgrasp.perception.base import Detection, Image, Mask, TextSegmenter


def rectangle(left: int, top: int, right: int, bottom: int) -> Mask:
    mask = np.zeros((20, 20), dtype=bool)
    mask[top:bottom, left:right] = True
    return mask


class FakeDetector:
    def __init__(self, known: dict[str, Detection]) -> None:
        self._known = known

    def detect(self, rgb: Image, prompts: list[str]) -> list[list[Detection]]:
        return [[self._known[p]] if p in self._known else [] for p in prompts]


class BoxSegmenter:
    def segment(self, rgb: Image, detections: list[Detection]) -> list[Mask]:
        boxes = [[int(value) for value in d.box] for d in detections]
        return [rectangle(*box) for box in boxes]


def test_find_keeps_prompt_order_and_applies_threshold() -> None:
    mug, pen = Detection((0, 0, 4, 4), 0.9), Detection((5, 5, 9, 9), 0.05)
    cup = Detection((0, 0, 4, 4), 0.9)  # same object, found with another prompt
    model = TextSegmenter(FakeDetector({"mug": mug, "pen": pen, "cup": cup}), BoxSegmenter(), 0.1)
    result = model.find(np.zeros((20, 20, 3), np.uint8), ["pen", "mug", "dog", "cup"], None)
    assert result[0] is None and result[2] is None
    for segment in (result[1], result[3]):
        assert segment is not None
        assert np.array_equal(segment.mask, rectangle(0, 0, 4, 4))


def test_first_confident_name_is_used() -> None:
    weak, good, best = (
        Detection((1.0, 1.0, 5.0, 5.0), 0.05),
        Detection((6.0, 6.0, 9.0, 9.0), 0.3),
        Detection((10.0, 10.0, 15.0, 15.0), 0.6),
    )
    detector = FakeDetector({"cup": weak, "mug": good, "bowl": best})
    model = TextSegmenter(detector, BoxSegmenter(), threshold=0.2)
    queries = [["cup", "mug", "bowl"], ["cup"], [], ["mug"]]
    result = model.find_any(np.zeros((20, 20, 3), np.uint8), queries, None)
    assert [s and s.detection for s in result] == [good, None, None, good]


def test_boxes_outside_the_region_are_ignored() -> None:
    class TwoBoxes:
        def detect(self, rgb: Image, prompts: list[str]) -> list[list[Detection]]:
            return [[Detection((0, 0, 4, 4), 0.9), Detection((10, 10, 14, 14), 0.5)]]

    model = TextSegmenter(TwoBoxes(), BoxSegmenter(), 0.1)
    image = np.zeros((20, 20, 3), np.uint8)
    inside = model.best(image, ["tape"], (8.0, 8.0, 20.0, 20.0))[0]
    assert inside is not None and inside.score == 0.5
    assert model.best(image, ["tape"], (18.0, 18.0, 20.0, 20.0)) == [None]


def test_mask_matching() -> None:
    truth = {"mug": rectangle(0, 0, 10, 10), "bowl": rectangle(10, 0, 20, 10)}
    assert mask_iou(truth["mug"], truth["mug"]) == 1.0
    assert mask_iou(truth["mug"], truth["bowl"]) == 0.0
    assert mask_iou(truth["mug"], rectangle(0, 0, 5, 10)) == 0.5
    assert match_object(rectangle(1, 0, 11, 10), truth) == "mug"
    assert match_object(rectangle(0, 15, 20, 20), truth) is None


def test_summary_separates_failures() -> None:
    def query(target: str | None, selected: str | None, score: float) -> Query:
        return Query(0, "x", "category" if target else "absent", target, score, selected, 0.8)

    present = [
        query("mug", "mug", 0.9),
        query("mug", "bowl", 0.9),
        query("mug", None, 0.9),
        query("mug", "mug", 0.1),
    ]
    row = summarize(present, threshold=0.5)
    assert (row["correct"], row["wrong_object"], row["background"], row["not_found"]) == (1,) * 4
    absent = [query(None, "mug", 0.9), query(None, "mug", 0.2)]
    assert rejection(present + absent, threshold=0.5)["rejection_rate"] == 0.5


@pytest.mark.needs_assets
@pytest.mark.skipif(
    os.environ.get("LANGGRASP_TEST_MODELS") != "1", reason="downloads models, run by hand"
)
def test_real_models_find_objects(scene_config: SceneConfig) -> None:
    from langgrasp.perception.models import load_text_segmenter

    model = load_text_segmenter(load_perception_config())
    queries = next(iter(run_perception(model, range(1000, 1001), scene_config, absent_prompts=0)))
    row = summarize(queries, model.threshold)
    assert row["correct"] >= 0.75 * row["prompts"]
    assert row["mean_iou_correct"] > 0.85
