"""Small planar geometry helpers; corridor overlap is NOT route blockage."""

from __future__ import annotations
import math
import numpy as np


def finite(value):
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def xy(pose):
    p = pose.get("position", {})
    values = [finite(p.get("x")), finite(p.get("y"))]
    return None if None in values else np.array(values, dtype=float)


def path_xy(points):
    # Do not bridge invalid sections by silently removing invalid points.
    values = [xy(p["pose"]) for p in points]
    if len(values) < 2 or any(p is None for p in values):
        return None
    arr = np.array(values)
    arr = arr[np.r_[True, np.linalg.norm(np.diff(arr, axis=0), axis=1) > 1e-6]]
    return arr if len(arr) > 1 else None


def project(point, path):
    delta = np.diff(path, axis=0)
    lengths = np.linalg.norm(delta, axis=1)
    u = np.clip(np.sum((point - path[:-1]) * delta, axis=1) / lengths**2, 0, 1)
    foot = path[:-1] + u[:, None] * delta
    distances = np.linalg.norm(point - foot, axis=1)
    j = int(np.argmin(distances))
    arc = np.r_[0.0, np.cumsum(lengths)]
    return float(arc[j] + u[j] * lengths[j]), float(distances[j])


def clip_path(path, start, end):
    lengths = np.linalg.norm(np.diff(path, axis=0), axis=1)
    arc = np.r_[0.0, np.cumsum(lengths)]
    start, end = max(0.0, start), min(float(arc[-1]), end)
    if end <= start:
        return None

    def at(s):
        j = min(int(np.searchsorted(arc, s, side="right") - 1), len(lengths) - 1)
        return path[j] + (s - arc[j]) / lengths[j] * (path[j + 1] - path[j])

    return np.vstack([at(start), path[(arc > start) & (arc < end)], at(end)])


def footprint(obj):
    """BBox/local polygon to world XY. Unknown orientation => abstain."""
    center = xy(obj["pose"])
    shape = obj.get("shape", {})
    dims = shape.get("dimensions_m", {})
    dx, dy = finite(dims.get("x")), finite(dims.get("y"))
    kind = shape.get("type")
    if center is None:
        return None
    if kind == 1 and dx is not None and dx > 0:
        # Circumscribed circle polygon; conservative geometric approximation.
        angles = np.arange(32) * 2 * np.pi / 32
        radius = dx / (2 * np.cos(np.pi / 32))
        return center + radius * np.column_stack([np.cos(angles), np.sin(angles)])
    if obj.get("orientation_availability") not in (1, 2):
        return None
    q = obj["pose"].get("orientation", {})
    values = [finite(q.get(k)) for k in ("x", "y", "z", "w")]
    if None in values or np.linalg.norm(values) < 1e-9:
        return None
    x, y, z, w = np.array(values) / np.linalg.norm(values)
    yaw = math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
    if kind == 0 and dx is not None and dy is not None and min(dx, dy) > 0:
        local = np.array([[-dx, -dy], [dx, -dy], [dx, dy], [-dx, dy]]) / 2
    elif kind == 2 and obj.get("orientation_availability") == 2:
        points = shape.get("footprint", ())
        vals = [[finite(p.get("x")), finite(p.get("y"))] for p in points]
        if len(vals) < 3 or any(None in p for p in vals):
            return None
        local = np.array(vals)
    else:
        return None
    rotation = np.array(
        [[math.cos(yaw), -math.sin(yaw)], [math.sin(yaw), math.cos(yaw)]]
    )
    return local @ rotation.T + center


def point_segment_distance(p, a, b):
    delta = b - a
    t = np.clip(np.dot(p - a, delta) / max(float(np.dot(delta, delta)), 1e-20), 0, 1)
    return float(np.linalg.norm(p - (a + t * delta)))


def _cross(a, b):
    return float(a[0] * b[1] - a[1] * b[0])


def segment_distance(a, b, c, d):
    # Nonparallel intersection, plus endpoint distances (also handles collinearity).
    den = _cross(b - a, d - c)
    if abs(den) > 1e-12:
        u = _cross(c - a, d - c) / den
        v = _cross(c - a, b - a) / den
        if 0 <= u <= 1 and 0 <= v <= 1:
            return 0.0
    return min(
        point_segment_distance(a, c, d),
        point_segment_distance(b, c, d),
        point_segment_distance(c, a, b),
        point_segment_distance(d, a, b),
    )


def inside(p, polygon):
    hit = False
    for a, b in zip(polygon, np.roll(polygon, -1, axis=0)):
        if (a[1] > p[1]) != (b[1] > p[1]):
            x = a[0] + (p[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
            if p[0] < x:
                hit = not hit
    return hit


def corridor_overlap(polygon, path, half_width):
    """Polygon intersects a finite buffered reference centerline."""
    if polygon is None or path is None:
        return None
    if any(inside(p, polygon) for p in path):
        return True
    return any(
        segment_distance(a, b, c, d) <= half_width
        for a, b in zip(path[:-1], path[1:])
        for c, d in zip(polygon, np.roll(polygon, -1, axis=0))
    )
