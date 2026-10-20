"""Reusable numeric parameter validation."""

import math


def positive(name: str, value: float, allow_zero: bool = False) -> None:
    """Validate a finite positive or nonnegative numeric parameter.

    Args:
        name: Parameter name used in error messages.
        value: Numeric value to validate.
        allow_zero: Whether zero is accepted.

    Returns:
        None.

    Raises:
        ValueError: If the value is boolean, nonfinite, or outside the allowed range.
    """
    if isinstance(value, bool) or not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    if value < 0 or (value == 0 and not allow_zero):
        raise ValueError(
            f"{name} must be {'nonnegative' if allow_zero else 'positive'}"
        )
