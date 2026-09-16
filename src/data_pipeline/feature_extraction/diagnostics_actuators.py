"""Features from /diagnostics/actuators.

Message schema: diagnostic_msgs/msg/DiagnosticArray, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from ._array_features import extract_diagnostics
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class DiagnosticsActuatorsFeatures(TopicFeatures):
    """Sample-aligned features for /diagnostics/actuators."""


class DiagnosticsActuators(TopicFeatureExtractor):
    """Extract selected summaries and structured evidence from this topic."""

    TOPIC = "/diagnostics/actuators"
    MESSAGE_TYPE = "diagnostic_msgs/msg/DiagnosticArray"
    RESULT_TYPE = DiagnosticsActuatorsFeatures
    NUMERIC_FIELDS = frozenset(
        (
            "status_count",
            "ok_count",
            "warn_count",
            "error_count",
            "stale_count",
            "unknown_level_count",
        )
    )
    RECORD_FIELDS = frozenset(
        (
            "statuses",
            "max_reported_level",
        )
    )

    def _extract_row(self, message):
        return extract_diagnostics(message)
