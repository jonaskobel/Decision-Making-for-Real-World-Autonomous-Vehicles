"""Features from /tf_static.

Message schema: tf2_msgs/msg/TFMessage, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from ._array_features import extract_transforms
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class TfStaticFeatures(TopicFeatures):
    """Sample-aligned features for /tf_static."""


class TfStatic(TopicFeatureExtractor):
    """Extract selected summaries and structured evidence from this topic."""

    TOPIC = "/tf_static"
    MESSAGE_TYPE = "tf2_msgs/msg/TFMessage"
    RESULT_TYPE = TfStaticFeatures
    NUMERIC_FIELDS = frozenset(("transform_count",))
    RECORD_FIELDS = frozenset(("transforms",))

    def _extract_row(self, message):
        return extract_transforms(message)
