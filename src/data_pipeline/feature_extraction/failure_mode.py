"""Reported control modes; a non-autonomous mode is not itself a failure."""

from dataclasses import dataclass
from numbers import Integral
from typing import Any

import numpy as np
from numpy.typing import NDArray

from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class FailureModeFeatures(TopicFeatures):
    """Control-mode samples, including repetitions and the original timestamps."""

    @property
    def modes(self) -> NDArray[np.uint8]:
        modes = np.asarray(self.records["mode"], dtype=np.uint8)
        modes.setflags(write=False)
        return modes


class FailureModeDetection(TopicFeatureExtractor):
    """Collect /vehicle/status/control_mode without inferring failure labels."""

    TOPIC = "/vehicle/status/control_mode"
    MESSAGE_TYPE = "autoware_vehicle_msgs/msg/ControlModeReport"
    FEATURES = {"mode": "mode"}
    RECORD_FIELDS = frozenset({"mode"})
    RESULT_TYPE = FailureModeFeatures

    def _extract_row(self, message: Any) -> dict[str, Any]:
        mode = message.mode
        if (
            isinstance(mode, bool)
            or not isinstance(mode, Integral)
            or not 0 <= mode <= 255
        ):
            raise ValueError("Control mode must be a uint8 value.")
        return {"mode": int(mode)}
