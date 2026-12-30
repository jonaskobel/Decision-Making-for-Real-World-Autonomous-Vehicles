"""NumPy geometry shared by rules and analysis; no ROS or plotting imports."""

import numpy as np


def rotation(quaternion: np.ndarray) -> np.ndarray:
    """Build a 3D rotation.

    Args: quaternion is XYZW (4,).
    Returns: Rotation matrix (3,3). Raises: ValueError for invalid quaternion.
    """
    q = np.asarray(quaternion, dtype=float)
    norm = np.linalg.norm(q)
    if q.shape != (4,) or not np.isfinite(q).all() or norm < 1e-12:
        raise ValueError("Invalid quaternion")
    x, y, z, w = q / norm
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    )


def transform_matrix(position, orientation) -> np.ndarray:
    """Build a homogeneous pose.

    Args: position is XYZ; orientation is XYZW.
    Returns: Parent-from-local matrix (4,4).
    """
    matrix = np.eye(4)
    matrix[:3, :3] = rotation(orientation)
    matrix[:3, 3] = position
    return matrix


def transform_points(points: np.ndarray, matrix: np.ndarray) -> np.ndarray:
    """Transform point rows.

    Args: points has shape (N,3); matrix is target-from-source (4,4).
    Returns: Target XYZ array (N,3).
    """
    return points @ matrix[:3, :3].T + matrix[:3, 3]


def sector_mask(points: np.ndarray, angle_deg: float, radius_m: float) -> np.ndarray:
    """Select ego-relative centres in a sector.

    Args: points is (N,2+) with x forward/y left; angle_deg is full angle.
        radius_m is the inclusive radial limit.
    Returns: Boolean mask (N,).
    """
    distance = np.linalg.norm(points[:, :2], axis=1)
    angle = np.arctan2(points[:, 1], points[:, 0])
    return (
        np.isfinite(distance)
        & (distance <= radius_m)
        & (np.abs(angle) <= np.deg2rad(angle_deg / 2))
    )


def sector_polygon(angle_deg: float, radius_m: float, count: int = 60) -> np.ndarray:
    """Create a closed influence polygon.

    Args: angle_deg/radius_m define the sector; count controls drawing resolution.
    Returns: XY array including the origin at both ends.
    """
    angles = np.linspace(-angle_deg / 2, angle_deg / 2, count) * np.pi / 180
    arc = radius_m * np.column_stack((np.cos(angles), np.sin(angles)))
    return np.vstack(([0.0, 0.0], arc, [0.0, 0.0]))


def box_polygon(position, yaw: float, dimensions) -> np.ndarray:
    """Compute a closed 2D oriented bounding rectangle.

    Args: position is XY; yaw radians; dimensions contains length and width.
    Returns: Five XY vertices.
    """
    length, width = dimensions[:2]
    corners = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1], [-1, -1]]) * [
        length / 2,
        width / 2,
    ]
    c, s = np.cos(yaw), np.sin(yaw)
    return corners @ np.array([[c, s], [-s, c]]) + position[:2]


def segment_overlap(positions, yaws, dimensions, start, end, half_width) -> np.ndarray:
    """Test oriented rectangles against a buffered path segment using SAT.

    Args: object arrays align by row; start/end are XY; half_width is metres.
    Returns: Overlap mask. Segment ends are conservatively extended by half_width.
    """
    delta = end - start
    length = np.linalg.norm(delta)
    if length < 1e-9:
        return np.zeros(len(positions), dtype=bool)
    axis = delta / length
    normal = np.array([-axis[1], axis[0]])
    offset = positions[:, :2] - (start + end) / 2
    forward = np.column_stack((np.cos(yaws), np.sin(yaws)))
    left = np.column_stack((-np.sin(yaws), np.cos(yaws)))
    h1, h2 = dimensions[:, 0] / 2, dimensions[:, 1] / 2
    path_length = length / 2 + half_width
    hit = np.abs(offset @ axis) <= path_length + h1 * np.abs(
        forward @ axis
    ) + h2 * np.abs(left @ axis)
    hit &= np.abs(offset @ normal) <= half_width + h1 * np.abs(
        forward @ normal
    ) + h2 * np.abs(left @ normal)
    hit &= np.abs(np.sum(offset * forward, axis=1)) <= h1 + path_length * np.abs(
        forward @ axis
    ) + half_width * np.abs(forward @ normal)
    hit &= np.abs(np.sum(offset * left, axis=1)) <= h2 + path_length * np.abs(
        left @ axis
    ) + half_width * np.abs(left @ normal)
    return hit


def corridor_overlap(positions, yaws, dimensions, path, half_width) -> np.ndarray:
    """Test object rectangles against the reference corridor.

    Args: positions/yaws/dimensions align; path is XY polyline; half_width metres.
    Returns: Conservative area-overlap mask, not proof that passage is impossible.
    """
    result = np.zeros(len(positions), dtype=bool)
    if not len(positions) or len(path) < 2:
        return result
    # Exact broad-phase rejection: a rectangle cannot intersect a buffered path
    # if even its enclosing circle is outside the path's axis-aligned bounds.
    radius = np.linalg.norm(dimensions[:, :2], axis=1) / 2 + half_width * np.sqrt(2)
    lower, upper = np.min(path, axis=0), np.max(path, axis=0)
    near = (positions[:, :2] + radius[:, None] >= lower).all(axis=1) & (
        positions[:, :2] - radius[:, None] <= upper
    ).all(axis=1)
    indices = np.flatnonzero(near)
    if not len(indices):
        return result
    for start, end in zip(path[:-1], path[1:]):
        result[indices] |= segment_overlap(
            positions[indices],
            yaws[indices],
            dimensions[indices],
            start,
            end,
            half_width,
        )
    return result
