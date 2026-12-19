"""Perception models from Hugging Face, run on the CPU or on a GPU if there is one."""

from collections.abc import Callable
from typing import Any

import torch
from transformers import (
    AutoProcessor,
    GroundingDinoForObjectDetection,
    Owlv2ForObjectDetection,
    Sam2Model,
    Sam2Processor,
)
from transformers.utils import logging

from langgrasp.config import PerceptionConfig
from langgrasp.perception.base import Detection, Detector, Image, Mask, TextSegmenter

MIN_SCORE = 0.01  # only removes the long tail, the real threshold is applied later
MAX_DETECTIONS = 20

logging.set_verbosity_error()
logging.disable_progress_bar()


def _device() -> str:
    # Old GPUs such as the GTX 1050 are not supported by current PyTorch builds.
    return "cuda" if torch.cuda.is_available() else "cpu"


def _ranked(result: dict[str, Any]) -> list[Detection]:
    detections = [
        Detection(tuple(box), score)
        for box, score in zip(result["boxes"].tolist(), result["scores"].tolist(), strict=True)
    ]
    return sorted(detections, key=lambda d: -d.score)[:MAX_DETECTIONS]


class Owlv2Detector:
    """Compares the text embedding with the embedding of every image patch."""

    def __init__(self, model: str, revision: str) -> None:
        self._processor = AutoProcessor.from_pretrained(model, revision=revision)
        self._model = Owlv2ForObjectDetection.from_pretrained(model, revision=revision)
        self._model.to(_device()).eval()

    @torch.inference_mode()
    def detect(self, rgb: Image, prompts: list[str]) -> list[list[Detection]]:
        # The image is encoded once, so additional prompts cost almost nothing.
        texts = [f"a photo of a {prompt}" for prompt in prompts]
        # The text encoder reads at most 16 tokens, longer prompts are cut off.
        inputs = self._processor(text=[texts], images=rgb, return_tensors="pt", truncation=True)
        outputs = self._model(**inputs.to(_device()))
        result = self._processor.post_process_grounded_object_detection(
            outputs, threshold=0.0, target_sizes=[rgb.shape[:2]]
        )[0]
        # The result keeps only the best prompt per box, but prompts have to be independent here.
        scores = outputs.logits[0].sigmoid()
        found = []
        for index in range(len(prompts)):
            keep = scores[:, index] >= MIN_SCORE
            found.append(_ranked({"boxes": result["boxes"][keep], "scores": scores[keep, index]}))
        return found


class GroundingDinoDetector:
    """Mixes text and image features inside the network, so every prompt needs its own pass."""

    def __init__(self, model: str, revision: str) -> None:
        self._processor = AutoProcessor.from_pretrained(model, revision=revision)
        self._model = GroundingDinoForObjectDetection.from_pretrained(model, revision=revision)
        self._model.to(_device()).eval()

    @torch.inference_mode()
    def detect(self, rgb: Image, prompts: list[str]) -> list[list[Detection]]:
        found = []
        for prompt in prompts:
            text = f"{prompt.lower()}."  # the format the model was trained with
            inputs = self._processor(text=text, images=rgb, return_tensors="pt").to(_device())
            outputs = self._model(**inputs)
            result = self._processor.post_process_grounded_object_detection(
                outputs,
                inputs.input_ids,
                threshold=MIN_SCORE,
                text_threshold=MIN_SCORE,
                target_sizes=[rgb.shape[:2]],
            )[0]
            found.append(_ranked(result))
        return found


class Sam2Segmenter:
    def __init__(self, model: str, revision: str) -> None:
        self._processor = Sam2Processor.from_pretrained(model, revision=revision)
        self._model = Sam2Model.from_pretrained(model, revision=revision)
        self._model.to(_device()).eval()

    @torch.inference_mode()
    def segment(self, rgb: Image, detections: list[Detection]) -> list[Mask]:
        if not detections:
            return []
        boxes = [[list(detection.box) for detection in detections]]
        inputs = self._processor(images=rgb, input_boxes=boxes, return_tensors="pt").to(_device())
        outputs = self._model(**inputs, multimask_output=False)
        masks = self._processor.post_process_masks(outputs.pred_masks.cpu(), [rgb.shape[:2]])[0]
        return [mask.numpy().astype(bool) for mask in masks[:, 0]]


def load_text_segmenter(config: PerceptionConfig) -> TextSegmenter:
    detectors: dict[str, Callable[[str, str], Detector]] = {
        "owlv2": Owlv2Detector,
        "grounding_dino": GroundingDinoDetector,
    }
    detector = detectors[config.detector.type](config.detector.model, config.detector.revision)
    segmenter = Sam2Segmenter(config.segmenter.model, config.segmenter.revision)
    return TextSegmenter(detector, segmenter, config.detector.threshold)
