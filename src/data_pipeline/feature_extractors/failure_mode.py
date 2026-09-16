
from dataclasses import dataclass, field
import numpy as np
from numpy.typing import NDArray
from data_pipeline.feature_extractors.extractor import FeatureExtractor

@dataclass(frozen=True, slots=True, eq=False)
class FailureModeFeatures:
    """Extracted control modes with shared timestamps."""

    sample_count: int
    start_time_ns: int | None
    end_time_ns: int | None
    timestamps_ns: NDArray[np.int64] = field(repr=False)

    modes: NDArray[np.uint8]


class FailureModeDetection(FeatureExtractor):
    """Collect mode states from /vehicle/status/control_mode.

    Preserve every reported mode in arrival order, including repetitions.
    Use a new instance for each time window.
    finalize() closes extraction and releases the lists.
    """

    def __init__(self) -> None:
        super().__init__({"mode": "mode"})
        self._timestamps_ns: list[int] = []
        self._result: FailureModeFeatures | None = None

    def process(self, message: Any) -> None:
        if self._result is not None:
            raise RuntimeError(
                "The extractor is closed. "
                "Use a new FailureModeDetection instance."
            )

        # ControlModeReport stores its timestamp directly in stamp.
        stamp = message.stamp
        timestamp_ns = stamp.sec * 1_000_000_000 + stamp.nanosec

        super().process(message)
        self._timestamps_ns.append(timestamp_ns)

    def finalize(self) -> FailureModeFeatures:
        if self._result is not None:
            return self._result

        values = self._values
        if values is None:
            raise RuntimeError("The value buffers have already been released.")

        sample_count = len(self._timestamps_ns)
        timestamps = np.asarray(self._timestamps_ns, dtype=np.int64)
        timestamps.setflags(write=False)

        # Convert the mode list once when finalizing extraction.
        result = FailureModeFeatures(
            sample_count=sample_count,
            start_time_ns=self._timestamps_ns[0] if sample_count else None,
            end_time_ns=self._timestamps_ns[-1] if sample_count else None,
            timestamps_ns=timestamps,
            modes=np.asarray(values["mode"], dtype=np.uint8),
        )

        self._result = result
        self._release_values()
        self._timestamps_ns.clear()
        return result