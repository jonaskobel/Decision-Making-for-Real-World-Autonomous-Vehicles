from dataclasses import dataclass, field
import numpy as np
from numpy.typing import NDArray


@dataclass(frozen=True, slots=True, eq=False)
class NumericSeries:
    """Numerische Messreihe; Statistiken werden bei Bedarf berechnet."""

    _data: NDArray[np.float64] = field(repr=False)

    def __post_init__(self) -> None:
        self._data.setflags(write=False)

    def values(self) -> NDArray[np.float64]:
        """Gespeicherte Werte zurückgeben, ohne sie zu kopieren."""
        return self._data

    def mean(self) -> float:
        return (
            float(self._data.mean())
            if self._data.size
            else float("nan")
        )

    def min(self) -> float:
        return (
            float(self._data.min())
            if self._data.size
            else float("nan")
        )

    def max(self) -> float:
        return (
            float(self._data.max())
            if self._data.size
            else float("nan")
        )

    def std(self, ddof: int = 0) -> float:
        if not isinstance(ddof, int) or ddof < 0:
            raise ValueError(
                "ddof muss eine nichtnegative Ganzzahl sein."
            )

        if self._data.size <= ddof:
            return float("nan")

        return float(self._data.std(ddof=ddof))