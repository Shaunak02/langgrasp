"""Perception benchmark: does a text prompt lead to the mask of the right object?"""

from collections.abc import Iterator
from dataclasses import asdict, dataclass
from statistics import mean, median
from time import perf_counter
from typing import Any

import numpy as np

from langgrasp.config import PerceptionConfig, SceneConfig
from langgrasp.eval.metrics import wilson_interval
from langgrasp.perception.base import Mask, TextSegmenter
from langgrasp.sim.camera import observe, workspace_region
from langgrasp.sim.scene import build_scene

MIN_OVERLAP = 0.1  # below this IoU a mask is counted as background
LATENCY_RUNS = 10


@dataclass(frozen=True)
class Query:
    """One prompt on one image. The threshold is not applied yet."""

    seed: int
    prompt: str
    kind: str  # "category", "description" or "absent"
    target: str | None  # None if no such object is in the scene
    score: float
    selected: str | None  # object that the mask covers, None for background
    iou: float  # with the target


def mask_iou(a: Mask, b: Mask) -> float:
    union = np.count_nonzero(a | b)
    return np.count_nonzero(a & b) / union if union else 0.0


def match_object(mask: Mask, truth: dict[str, Mask]) -> str | None:
    """Name of the object that fits the mask best."""
    overlap = {name: mask_iou(mask, other) for name, other in truth.items()}
    best = max(overlap, key=lambda name: overlap[name])
    return best if overlap[best] >= MIN_OVERLAP else None


def run_perception(
    model: TextSegmenter, seeds: range, config: SceneConfig, absent_prompts: int | None = None
) -> Iterator[list[Query]]:
    """Yield the queries of each scene. absent_prompts limits the prompts for missing objects."""
    for seed in seeds:
        scene = build_scene(seed, config)
        observation, truth = observe(scene)
        present = {obj.category for obj in scene.objects}
        absent = sorted({obj.category for obj in config.objects} - present)
        if absent_prompts is not None:
            absent = list(np.random.default_rng(seed).permutation(absent)[:absent_prompts])
        tasks: list[tuple[str, str, str | None]] = []
        for obj in scene.objects:
            tasks.append((obj.category, "category", obj.name))
            tasks.append((obj.description, "description", obj.name))
        tasks += [(str(category), "absent", None) for category in absent]

        prompts = [prompt for prompt, _, _ in tasks]
        best = model.best(observation.rgb, prompts, workspace_region(scene))
        masks = iter(model.segmenter.segment(observation.rgb, [d for d in best if d is not None]))
        queries = []
        for (prompt, kind, target), detection in zip(tasks, best, strict=True):
            selected, iou = None, 0.0
            if detection is not None:
                mask = next(masks)
                selected = match_object(mask, truth)
                iou = mask_iou(mask, truth[target]) if target else 0.0
            score = detection.score if detection else 0.0
            queries.append(
                Query(seed, prompt, kind, target, round(score, 4), selected, round(iou, 4))
            )
        yield queries


def measure_latency(model: TextSegmenter, seeds: range, config: SceneConfig) -> dict[str, float]:
    """Median seconds for a single command, without loading the models."""
    detect, segment = [], []
    for seed in seeds[:LATENCY_RUNS]:
        scene = build_scene(seed, config)
        rgb = observe(scene)[0].rgb
        start = perf_counter()
        found = model.detector.detect(rgb, [scene.objects[0].category])[0]
        middle = perf_counter()
        model.segmenter.segment(rgb, found[:1])
        detect.append(middle - start)
        segment.append(perf_counter() - middle)
    return {
        "detect_s": round(median(detect), 2),
        "segment_s": round(median(segment), 2),
    }


def summarize(queries: list[Query], threshold: float) -> dict[str, Any]:
    """Rates for prompts whose target is in the scene."""
    accepted = [q for q in queries if q.score >= threshold]
    correct = [q for q in accepted if q.selected == q.target]
    low, high = wilson_interval(len(correct), len(queries))
    return {
        "prompts": len(queries),
        "correct": len(correct),
        "correct_rate": round(len(correct) / len(queries), 4),
        "ci95": [round(low, 4), round(high, 4)],
        "wrong_object": sum(q.selected not in (q.target, None) for q in accepted),
        "background": sum(q.selected is None for q in accepted),
        "not_found": len(queries) - len(accepted),
        "mean_iou_correct": round(mean(q.iou for q in correct), 4) if correct else None,
    }


def rejection(queries: list[Query], threshold: float) -> dict[str, Any]:
    """How often prompts for missing objects are correctly refused."""
    absent = [q for q in queries if q.kind == "absent"]
    rejected = sum(q.score < threshold for q in absent)
    low, high = wilson_interval(rejected, len(absent))
    return {
        "prompts": len(absent),
        "rejected": rejected,
        "rejection_rate": round(rejected / len(absent), 4) if absent else None,
        "ci95": [round(low, 4), round(high, 4)],
    }


def to_json(
    queries: list[Query], seeds: range, config: PerceptionConfig, latency: dict[str, float]
) -> dict[str, Any]:
    threshold = config.detector.threshold
    return {
        "perception_config": config.model_dump(mode="json"),
        "seeds": [seeds.start, seeds.stop - 1],
        "latency_single_prompt": latency,
        "by_kind": {
            kind: summarize([q for q in queries if q.kind == kind], threshold)
            for kind in ("category", "description")
        },
        "absent": rejection(queries, threshold),
        "queries": [asdict(q) for q in queries],
    }


def format_table(queries: list[Query], threshold: float) -> str:
    """Markdown table with one row per object and prompt kind."""
    lines = [
        "| Object | Prompt | Correct | Rate | 95 % interval | Wrong | Not found | Mask IoU |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    present = [q for q in queries if q.target is not None]
    groups = {(q.target, q.kind, q.prompt) for q in present}
    rows = [
        (target, prompt, [q for q in present if (q.target, q.kind) == (target, kind)])
        for target, kind, prompt in sorted(groups)
    ]
    for kind in ("category", "description"):
        rows.append(("**all**", kind, [q for q in present if q.kind == kind]))
    for target, prompt, group in rows:
        row = summarize(group, threshold)
        low, high = row["ci95"]
        iou = row["mean_iou_correct"]
        lines.append(
            f"| {target} | {prompt} | {row['correct']}/{row['prompts']} "
            f"| {row['correct_rate']:.1%} | {low:.1%} to {high:.1%} "
            f"| {row['wrong_object'] + row['background']} | {row['not_found']} "
            f"| {'-' if iou is None else f'{iou:.2f}'} |"
        )
    absent = rejection(queries, threshold)
    if absent["prompts"]:
        lines.append(
            f"\nPrompts for missing objects refused: {absent['rejected']}/{absent['prompts']} "
            f"({absent['rejection_rate']:.1%})"
        )
    return "\n".join(lines)
