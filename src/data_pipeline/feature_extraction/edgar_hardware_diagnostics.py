"""Features from /edgar/hardware/diagnostics.

Message schema: diagnostic_msgs/msg/DiagnosticStatus, as recorded by EDGAR.
One instance collects one window; finalize() returns an immutable result.
"""

from dataclasses import dataclass
from ._array_features import extract_diagnostic_status
from .extractor import TopicFeatureExtractor, TopicFeatures


@dataclass(frozen=True, slots=True, eq=False)
class EdgarHardwareDiagnosticsFeatures(TopicFeatures):
    """Sample-aligned features for /edgar/hardware/diagnostics."""


class EdgarHardwareDiagnostics(TopicFeatureExtractor):
    """Extract selected summaries and structured evidence from this topic."""

    TOPIC = "/edgar/hardware/diagnostics"
    MESSAGE_TYPE = "diagnostic_msgs/msg/DiagnosticStatus"
    RESULT_TYPE = EdgarHardwareDiagnosticsFeatures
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
        return extract_diagnostic_status(message)
