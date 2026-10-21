"""Display polygons in ego coordinates; no relevance decisions."""

import numpy as np

from ..analysis.geometry import box_polygon


def nearby_polygon(radius_m: float) -> np.ndarray:
    """Create a closed circle around the ego pose reference.

    Args: radius_m is the configured proximity radius in metres.
    Returns: XY vertices approximating the circle with 120 segments.
    """
    angles = np.linspace(0, 2 * np.pi, 121)
    return radius_m * np.column_stack((np.cos(angles), np.sin(angles)))


def corridor_polygons(path: np.ndarray, half_width_m: float) -> np.ndarray:
    """Outline the same extended segment rectangles used by corridor_overlap.

    Args: path is the ego-relative XY reference polyline; half_width_m is the
        lateral margin and the extension at each segment end, in metres.
    Returns: Equally wound closed rectangles separated by NaN rows, or an
        empty (0, 2) array. A single filled SVG path prevents repeated opacity
        at overlaps. Degenerate or nonfinite segments are skipped.
    """
    polygons = []
    for start, end in zip(path[:-1], path[1:]):
        if not np.isfinite([start, end]).all():
            continue
        delta = end - start
        length = np.linalg.norm(delta)
        if length < 1e-9:
            continue
        polygon = box_polygon(
            (start + end) / 2,
            np.arctan2(delta[1], delta[0]),
            [length + 2 * half_width_m, 2 * half_width_m],
        )
        polygons.append(np.vstack((polygon, [np.nan, np.nan])))
    return np.vstack(polygons) if polygons else np.empty((0, 2))
