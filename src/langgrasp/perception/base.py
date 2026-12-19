"""Interfaces of the perception models and the types they exchange."""

from dataclasses import dataclass
from typing import Protocol

import numpy as np
from numpy.typing import NDArray

Image = NDArray[np.uint8]
Mask = NDArray[np.bool_]
Box = tuple[float, float, float, float]  # left, top, right, bottom in pixels


@dataclass(frozen=True)
class Detection:
    """Box with the confidence of the detector."""

    box: Box
    score: float


@dataclass(frozen=True)
class Segment:
    """Pixels of one object, and the detection they come from."""

    mask: Mask
    detection: Detection


class Detector(Protocol):
    def detect(self, rgb: Image, prompts: list[str]) -> list[list[Detection]]:
        """Detections for each prompt, highest score first. Prompts are independent."""
        ...


class Segmenter(Protocol):
    def segment(self, rgb: Image, detections: list[Detection]) -> list[Mask]:
        """Mask of the main object of each detection."""
        ...


@dataclass
class TextSegmenter:
    """Text to mask: the detector finds the object, the segmenter outlines it."""

    detector: Detector
    segmenter: Segmenter
    threshold: float

    def best(self, rgb: Image, prompts: list[str], region: Box | None) -> list[Detection | None]:
        """Most likely box for each prompt, however low its score.

        Boxes centred outside the region are ignored, so that parts of the robot are never chosen.
        """
        found = self.detector.detect(rgb, prompts)
        return [next((d for d in ds if _centred_in(d.box, region)), None) for ds in found]

    def find(self, rgb: Image, prompts: list[str], region: Box | None) -> list[Segment | None]:
        """Best match for each prompt, or None if the detector is not confident enough."""
        return self.find_any(rgb, [[prompt] for prompt in prompts], region)

    def find_any(
        self, rgb: Image, queries: list[list[str]], region: Box | None
    ) -> list[Segment | None]:
        """Like find, but with alternative prompts per query: the first confident one is used."""
        prompts = list(dict.fromkeys(prompt for query in queries for prompt in query))
        found = dict(zip(prompts, self.best(rgb, prompts, region), strict=True))
        best = [
            next((d for p in query if (d := found[p]) and d.score >= self.threshold), None)
            for query in queries
        ]
        confident = list(dict.fromkeys(d for d in best if d is not None))
        masks = dict(zip(confident, self.segmenter.segment(rgb, confident), strict=True))
        return [None if d is None else Segment(masks[d], d) for d in best]


def _centred_in(box: Box, region: Box | None) -> bool:
    if region is None:
        return True
    x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    return region[0] <= x <= region[2] and region[1] <= y <= region[3]
