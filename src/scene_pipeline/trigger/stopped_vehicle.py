"""Stationary vehicles ahead, with explicit geometry and duration thresholds."""

import numpy as np

from ..analysis.geometry import sector_mask
from ..config import StoppedVehicleConfig
from ..types import EvaluationContext, TriggerResult


class StoppedVehicleAheadTrigger:
    """Standing vehicle rule.

    Args: config defines sector, count, ground speed and minimum observed duration.
    """

    name = "stopped_vehicle_ahead"
    requires = ("ego.motion", "objects.tracked")

    def __init__(self, config: StoppedVehicleConfig):
        """Store hyperparameters. Args: config is validated. Returns: None."""
        self.config = config

    def evaluate(self, context: EvaluationContext) -> TriggerResult:
        """Find stationary anchors.

        Args: context supplies ego-relative geometry and measured history.
        Returns: Rule result; incomplete geometry cannot prove FALSE.
        """
        geometry = context.geometry
        if geometry is None:
            return TriggerResult(
                self.name, "unknown", evidence={"reason": "missing_fresh_geometry"}
            )
        cfg = self.config
        candidates = sector_mask(geometry.position, cfg.opening_angle_deg, cfg.radius_m)
        candidates &= geometry.distance >= cfg.min_distance_m
        candidates &= np.isin(geometry.objects.labels, (1, 2, 3, 4))
        candidates &= geometry.valid & (geometry.speed <= cfg.max_stationary_speed_mps)
        if cfg.require_corridor_overlap:
            candidates &= geometry.corridor_overlap
        anchors, durations = [], {}
        for index in np.flatnonzero(candidates):
            identity = str(geometry.ids[index])
            duration = context.history.motion_duration(
                identity, context.state.timestamp_ns, cfg.max_stationary_speed_mps
            )
            if duration is not None and duration >= cfg.min_stationary_duration_s:
                anchors.append(identity)
                durations[identity] = duration
        status = "true" if len(anchors) >= cfg.min_vehicle_count else "false"
        if status == "false" and not geometry.valid.all():
            status = "unknown"
        return TriggerResult(
            self.name,
            status,
            tuple(anchors),
            {
                "stationary_for_s": durations,
                "corridor_source": geometry.corridor_source,
                "reason": "stationary_vehicle_occupies_reference_corridor",
            },
        )
