"""Where two nets run next to each other, from the copper in check.json."""
import math
from dataclasses import dataclass, field

import numpy as np

from .layout import Layout
from .runs import Array

STEP = 0.05                          # mm between the points that are compared


@dataclass
class Span:
    """Where a neighbour is close to the victim on one layer."""
    layer: str
    length_mm: float
    gap_mm: float                    # smallest, edge to edge
    points: Array = field(repr=False)            # on the victim


def spans(layout: Layout, victim: list[str], neighbour: list[str], within_mm: float = 0.5) -> list[Span]:
    """Both nets on the same layer, with at most this gap. Longest first."""
    out = []
    mine, theirs = [t for t in layout.tracks if t["net"] in victim], [t for t in layout.tracks if t["net"] in neighbour]
    for layer in sorted({t["layer"] for t in mine} & {t["layer"] for t in theirs}):
        points, widths = _sample([t for t in mine if t["layer"] == layer])
        others, other_widths = _sample([t for t in theirs if t["layer"] == layer])
        gaps = np.empty(len(points))
        for start in range(0, len(points), 500):                 # in pieces, to keep the distance table small
            part = points[start:start + 500]
            distance = np.linalg.norm(part[:, None] - others[None], axis=2) - other_widths[None] / 2
            gaps[start:start + 500] = distance.min(1) - widths[start:start + 500] / 2
        close = gaps <= within_mm
        if close.any():
            out.append(Span(layer, float(close.sum()) * STEP, max(0.0, float(gaps.min())), points[close]))
    return sorted(out, key=lambda span: -span.length_mm)


def _sample(tracks: list[dict[str, object]]) -> tuple[Array, Array]:
    """Points every STEP along the tracks, and the width of the track at each."""
    points, widths, left = [], [], 0.0
    for track in tracks:
        corners: list[tuple[float, float]] = track["points"]     # type: ignore[assignment]
        for a, b in zip(corners, corners[1:]):
            length = math.dist(a, b)
            along = left
            while along < length:
                t = along / length
                points.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
                widths.append(float(track["width"]))             # type: ignore[arg-type]
                along += STEP
            left = along - length
    return np.array(points).reshape(-1, 2), np.array(widths)
