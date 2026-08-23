from dataclasses import dataclass, field, InitVar
from typing import TypeAlias

import numpy as np
import pandas as pd


TimeInput: TypeAlias = str | int | pd.Timestamp


@dataclass(frozen=True, slots=True)
class TimeFrame:
    start_ns: InitVar[TimeInput]
    end_ns: InitVar[TimeInput | None] = None

    start: int = field(init=False)
    end: int | None = field(init=False)

    def __post_init__(
        self,
        start_ns: TimeInput,
        end_ns: TimeInput | None,
    ) -> None:
        start = self._to_ns(start_ns)
        end = self._to_ns(end_ns) if end_ns is not None else None

        if end is not None and end < start:
            raise ValueError(
                "Das Ende des Zeitfensters liegt vor dem Start."
            )

        # Notwendig, weil die Dataclass frozen=True ist
        object.__setattr__(self, "start", start)
        object.__setattr__(self, "end", end)

    @staticmethod
    def _to_ns(value: TimeInput) -> int:
        if isinstance(value, (int, np.integer)):
            return int(value)

        timestamp = pd.Timestamp(value)

        if pd.isna(timestamp):
            raise ValueError(f"Ungültiger Zeitstempel: {value!r}")

        if timestamp.tzinfo is None:
            raise ValueError(
                f"Der Zeitstempel {value!r} enthält keine Zeitzone. "
                "Verwende beispielsweise '+00:00'."
            )

        return int(timestamp.tz_convert("UTC").value)

    @property
    def duration_ns(self) -> int | None:
        if self.end is None:
            return None

        return self.end - self.start

    @property
    def duration_s(self) -> float | None:
        if self.duration_ns is None:
            return None

        return self.duration_ns / 1e9

    def contains(self, timestamp_ns: int) -> bool:
        return (
            timestamp_ns >= self.start
            and (self.end is None or timestamp_ns <= self.end)
        )


@dataclass(frozen=True, slots=True)
class TimeFrameNs:
    """
    Zeitfenster, dessen Eingaben bereits Unix-Nanosekunden sind.
    """

    start_ns: InitVar[int]
    end_ns: InitVar[int | None] = None

    start: int = field(init=False)
    end: int | None = field(init=False)

    def __post_init__(
        self,
        start_ns: int,
        end_ns: int | None,
    ) -> None:
        start = self._validate_ns(start_ns)

        end = (
            self._validate_ns(end_ns)
            if end_ns is not None
            else None
        )

        if end is not None and end < start:
            raise ValueError(
                "Das Ende des Zeitfensters liegt vor dem Start."
            )

        object.__setattr__(self, "start", start)
        object.__setattr__(self, "end", end)

    @staticmethod
    def _validate_ns(value: int) -> int:
        if isinstance(value, bool) or not isinstance(
            value,
            (int, np.integer),
        ):
            raise TypeError(
                f"Der Zeitstempel muss eine Ganzzahl in "
                f"Nanosekunden sein, nicht {type(value).__name__}."
            )

        return int(value)

    @property
    def duration_ns(self) -> int | None:
        if self.end is None:
            return None

        return self.end - self.start

    @property
    def duration_s(self) -> float | None:
        if self.duration_ns is None:
            return None

        return self.duration_ns / 1e9

    def contains(self, timestamp_ns: int) -> bool:
        return (
            timestamp_ns >= self.start
            and (
                self.end is None
                or timestamp_ns <= self.end
            )
        )