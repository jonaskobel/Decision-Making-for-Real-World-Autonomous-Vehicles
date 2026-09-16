"""Features from /system/fail_safe/mrm_state.

Message schema: autoware_adapi_v1_msgs/msg/MrmState, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class SystemFailSafeMrmStateFeatures(TopicFeatures):
    """Sample-aligned features for /system/fail_safe/mrm_state."""


class SystemFailSafeMrmState(TopicFeatureExtractor):
    """Extract the fields explicitly listed in FEATURES from this topic."""

    TOPIC = "/system/fail_safe/mrm_state"
    MESSAGE_TYPE = "autoware_adapi_v1_msgs/msg/MrmState"
    RESULT_TYPE = SystemFailSafeMrmStateFeatures
    FEATURES = {
        "state": "state",
        "behavior": "behavior",
    }
    NUMERIC_FIELDS = frozenset(())
    RECORD_FIELDS = frozenset(
        (
            "state",
            "behavior",
        )
    )
