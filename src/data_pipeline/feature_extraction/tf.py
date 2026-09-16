"""Features from /tf.

Message schema: tf2_msgs/msg/TFMessage, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from ._array_features import extract_transforms
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class TfFeatures(TopicFeatures):
    """Sample-aligned features for /tf."""


class Tf(TopicFeatureExtractor):
    """Extract selected summaries and structured evidence from this topic."""

    TOPIC = "/tf"
    MESSAGE_TYPE = "tf2_msgs/msg/TFMessage"
    RESULT_TYPE = TfFeatures
    NUMERIC_FIELDS = frozenset(("transform_count",))
    RECORD_FIELDS = frozenset(("transforms",))

    def _extract_row(self, message):
        return extract_transforms(message)
