"""Small, schema-aware sensor summaries for per-topic extractors.

These functions inspect one decoded ROS message at a time. They never retain
image, point-cloud or occupancy-grid payloads, and do not decode image pixels.
Header timestamps and frame identifiers are handled by the extractor base.
"""

from collections.abc import Mapping
from math import isfinite, nan
from typing import Any

import numpy as np

__all__ = [
    "extract_camera_info",
    "extract_compressed_image",
    "extract_image",
    "extract_pointcloud",
    "extract_occupancy_grid",
    "extract_imu",
    "extract_nav_sat_fix",
]


def _read(message: Any, field: str) -> Any:
    """Accept ROS decoder objects as well as plain mapping fixtures."""
    return message[field] if isinstance(message, Mapping) else getattr(message, field)


def _floats(values: Any, *, length: int | None = None) -> tuple[float, ...]:
    result = tuple(float(value) for value in values)
    if length is not None and len(result) != length:
        raise ValueError(f"Expected {length} elements, got {len(result)}")
    return result


def _byte_count(data: Any) -> int:
    """Count bytes without copying buffers; uint8 lists have one byte per item."""
    try:
        return memoryview(data).nbytes
    except TypeError:
        return len(data)


def _vector(message: Any, axes: str = "xyz") -> dict[str, float]:
    return {axis: float(_read(message, axis)) for axis in axes}


def _pose(message: Any) -> dict[str, object]:
    return {
        "position": _vector(_read(message, "position")),
        "orientation": _vector(_read(message, "orientation"), "xyzw"),
    }


def extract_camera_info(message: Any) -> dict[str, object]:
    """Preserve raw-image intrinsics and calibration-size/ROI metadata.

    ``width`` and ``height`` are the calibration dimensions in CameraInfo,
    not a claim about the size of another (possibly resized) image topic.
    ``is_calibrated`` follows the ROS K[0] sentinel, not calibration accuracy.
    """
    k = _floats(_read(message, "k"), length=9)
    r = _floats(_read(message, "r"), length=9)
    p = _floats(_read(message, "p"), length=12)
    roi = _read(message, "roi")
    return {
        "width": int(_read(message, "width")),
        "height": int(_read(message, "height")),
        "distortion_model": str(_read(message, "distortion_model")),
        "fx": k[0],
        "fy": k[4],
        "cx": k[2],
        "cy": k[5],
        "is_calibrated": isfinite(k[0]) and k[0] != 0.0,
        "k": k,
        "r": r,
        "p": p,
        "d": _floats(_read(message, "d")),
        "binning_x": int(_read(message, "binning_x")),
        "binning_y": int(_read(message, "binning_y")),
        "roi": {
            "x_offset": int(_read(roi, "x_offset")),
            "y_offset": int(_read(roi, "y_offset")),
            "width": int(_read(roi, "width")),
            "height": int(_read(roi, "height")),
            "do_rectify": bool(_read(roi, "do_rectify")),
        },
    }


def extract_compressed_image(message: Any) -> dict[str, object]:
    """Summarize a compressed image without pixel decoding or payload storage."""
    return {
        "format": str(_read(message, "format")),
        "payload_byte_count": _byte_count(_read(message, "data")),
    }


def extract_image(message: Any) -> dict[str, object]:
    """Check the declared row layout without guessing channel/encoding rules."""
    width = int(_read(message, "width"))
    height = int(_read(message, "height"))
    step = int(_read(message, "step"))
    payload_size = _byte_count(_read(message, "data"))
    expected_size = height * step
    return {
        "width": width,
        "height": height,
        "encoding": str(_read(message, "encoding")),
        "step": step,
        "is_bigendian": bool(_read(message, "is_bigendian")),
        "payload_byte_count": payload_size,
        "expected_payload_byte_count": expected_size,
        "data_size_consistent": payload_size == expected_size,
    }


def extract_pointcloud(message: Any) -> dict[str, object]:
    """Summarize PointCloud2 layout, allowing padding between organized rows.

    Point count is declared width * height, including invalid points. ``is_dense``
    is the publisher's flag; point coordinates are not decoded or validated.
    """
    width = int(_read(message, "width"))
    height = int(_read(message, "height"))
    point_step = int(_read(message, "point_step"))
    row_step = int(_read(message, "row_step"))
    fields = tuple(
        {
            "name": str(_read(field, "name")),
            "offset": int(_read(field, "offset")),
            "datatype": int(_read(field, "datatype")),
            "count": int(_read(field, "count")),
        }
        for field in _read(message, "fields")
    )
    # PointField datatype identifiers from sensor_msgs; no XYZ-only assumption.
    datatype_bytes = {1: 1, 2: 1, 3: 2, 4: 2, 5: 4, 6: 4, 7: 4, 8: 8}
    fields_fit = all(
        field["datatype"] in datatype_bytes
        and field["offset"] >= 0
        and field["count"] > 0
        and field["offset"] + datatype_bytes[field["datatype"]] * field["count"]
        <= point_step
        for field in fields
    )
    point_count = width * height
    payload_size = _byte_count(_read(message, "data"))
    return {
        "width": width,
        "height": height,
        "point_count": point_count,
        "is_organized": height > 1,
        "is_dense": bool(_read(message, "is_dense")),
        "is_bigendian": bool(_read(message, "is_bigendian")),
        "point_step": point_step,
        "row_step": row_step,
        "field_count": len(fields),
        "fields": fields,
        "fields_fit_point_step": fields_fit,
        "row_stride_consistent": row_step >= width * point_step
        and (point_count == 0 or point_step > 0),
        "payload_byte_count": payload_size,
        "expected_payload_byte_count": row_step * height,
        "data_size_consistent": payload_size == row_step * height,
    }


def extract_occupancy_grid(message: Any) -> dict[str, object]:
    """Summarize cell values without assuming an occupied/free threshold.

    The usual -1 unknown sentinel is reported explicitly. Nonnegative int8
    values are summarized as known values, not interpreted as probabilities.
    Fractions use the actually supplied cell count, also reported separately
    from the declared map dimensions. Values outside [-1, 127] or nonintegral
    values are marked invalid rather than silently counted as known cells.
    """

    info = _read(message, "info")
    width = int(_read(info, "width"))
    height = int(_read(info, "height"))
    data = _read(message, "data")
    if isinstance(data, (bytes, bytearray)):
        cells = np.frombuffer(data, dtype=np.int8)
    elif isinstance(data, memoryview) and data.itemsize == 1:
        cells = np.frombuffer(data, dtype=np.int8)
    else:
        cells = np.asarray(data)
    if cells.ndim != 1:
        raise ValueError("OccupancyGrid data must be a one-dimensional int8 sequence")
    finite = np.isfinite(cells)
    integral = finite & (cells == np.floor(cells))
    unknown = integral & (cells == -1)
    known = integral & (cells >= 0) & (cells <= 127)
    known_values = cells[known]
    actual_count = int(cells.size)
    unknown_count = int(np.count_nonzero(unknown))
    known_count = int(known_values.size)
    load_time = _read(info, "map_load_time")
    return {
        "width": width,
        "height": height,
        "resolution": float(_read(info, "resolution")),
        "origin": _pose(_read(info, "origin")),
        "map_load_time_ns": int(_read(load_time, "sec")) * 1_000_000_000
        + int(_read(load_time, "nanosec")),
        "cell_count": width * height,
        "data_cell_count": actual_count,
        "data_size_consistent": actual_count == width * height,
        "unknown_count": unknown_count,
        "unknown_fraction": unknown_count / actual_count if actual_count else nan,
        "known_count": known_count,
        "invalid_count": actual_count - unknown_count - known_count,
        "known_min": float(known_values.min()) if known_count else nan,
        "known_max": float(known_values.max()) if known_count else nan,
        "known_mean": float(known_values.mean()) if known_count else nan,
    }


def extract_imu(message: Any) -> dict[str, object]:
    """Expose IMU estimates with the ROS absence/unknown-covariance semantics.

    A covariance beginning with -1 means that estimate is absent: its scalar
    components are NaN and ``*_available`` is false. All-zero covariance means
    unknown uncertainty, not a perfect estimate. Acceleration is used as
    published, without assuming that gravity was removed by the sensor.
    """
    result: dict[str, object] = {}
    for field, axes in (
        ("orientation", "xyzw"),
        ("angular_velocity", "xyz"),
        ("linear_acceleration", "xyz"),
    ):
        covariance = _floats(_read(message, f"{field}_covariance"), length=9)
        available = covariance[0] != -1.0
        result[f"{field}_available"] = available
        result[f"{field}_covariance"] = covariance
        result[f"{field}_covariance_known"] = (
            available
            and all(isfinite(value) for value in covariance)
            and any(value != 0.0 for value in covariance)
        )
        estimate = _read(message, field)
        for axis in axes:
            result[f"{field}_{axis}"] = (
                float(_read(estimate, axis)) if available else nan
            )
    return result


def extract_nav_sat_fix(message: Any) -> dict[str, object]:
    """Preserve WGS84 coordinates, fix status and ENU position covariance."""
    status = _read(message, "status")
    covariance_type = int(_read(message, "position_covariance_type"))
    status_value = int(_read(status, "status"))
    return {
        "latitude": float(_read(message, "latitude")),
        "longitude": float(_read(message, "longitude")),
        "altitude": float(_read(message, "altitude")),
        "status": status_value,
        "service": int(_read(status, "service")),
        "has_fix": status_value >= 0,
        "position_covariance_type": covariance_type,
        "position_covariance_known": covariance_type in (1, 2, 3),
        "position_covariance": _floats(_read(message, "position_covariance"), length=9),
    }
