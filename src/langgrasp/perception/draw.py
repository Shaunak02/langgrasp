"""Drawing of perception results."""

from pathlib import Path

import numpy as np
from PIL import Image as PilImage
from PIL import ImageDraw

from langgrasp.perception.base import Image, Segment

COLOUR = (40, 220, 90)


def save_overlay(rgb: Image, segment: Segment, label: str, path: Path) -> None:
    """Save the image with the mask tinted and the detection box on top."""
    tinted = rgb.copy()
    tinted[segment.mask] = (0.5 * rgb[segment.mask] + 0.5 * np.array(COLOUR)).astype(np.uint8)
    image = PilImage.fromarray(tinted)
    draw = ImageDraw.Draw(image)
    left, top, _, _ = segment.detection.box
    draw.rectangle(segment.detection.box, outline=COLOUR, width=2)
    draw.text((left, top - 14), f"{label} {segment.detection.score:.2f}", fill=COLOUR)
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)
