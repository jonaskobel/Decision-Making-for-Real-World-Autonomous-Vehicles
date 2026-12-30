"""Slow vehicle queues between ego and a frontmost anchor."""

import numpy as np

from ..config import QueueConfig
from ..types import EvaluationContext, TriggerResult


def following_vehicles(geometry, anchor: int, config: QueueConfig) -> tuple[str, ...]:
    """Find a consecutive queue behind one anchor.

    Args: geometry contains relative features; anchor is a row; config sets gaps.
    Returns: IDs ordered from anchor towards ego; only vehicles ahead of ego count.
    """
    x, y = geometry.position[:, 0], geometry.position[:, 1]
    eligible = geometry.valid & np.isin(geometry.objects.labels, (1, 2, 3, 4))
    eligible &= (x > 0) & (x < x[anchor]) & (geometry.speed <= config.max_speed_mps)
    eligible &= np.abs(y - y[anchor]) <= config.lateral_tolerance_m
    rows = np.flatnonzero(eligible)
    rows = rows[np.argsort(-x[rows])]
    previous, result = anchor, []
    for row in rows:
        gap = (
            x[previous]
            - x[row]
            - (geometry.dimensions[previous, 0] + geometry.dimensions[row, 0]) / 2
        )
        if gap > config.max_longitudinal_gap_m:
            break
        result.append(str(geometry.ids[row]))
        previous = row
    return tuple(result)


class VehicleQueueTrigger:
    """Queue rule. Args: config defines count, spacing and ground-speed thresholds."""

    name = "vehicle_queue"
    requires = ("ego.motion", "objects.tracked")

    def __init__(self, config: QueueConfig):
        """Store configuration. Args: config is validated. Returns: None."""
        self.config = config

    def evaluate(self, context: EvaluationContext) -> TriggerResult:
        """Find anchors with enough following vehicles.

        Args: context supplies relative geometry.
        Returns: Anchored evidence suitable for AND with the standing-vehicle rule.
        """
        geometry = context.geometry
        if geometry is None:
            return TriggerResult(self.name, "unknown")
        eligible = geometry.valid & np.isin(geometry.objects.labels, (1, 2, 3, 4))
        eligible &= (geometry.position[:, 0] > 0) & (
            geometry.speed <= self.config.max_speed_mps
        )
        followers = {}
        for row in np.flatnonzero(eligible):
            identities = following_vehicles(geometry, row, self.config)
            if len(identities) >= self.config.min_following_vehicle_count:
                followers[str(geometry.ids[row])] = identities
        status = "true" if followers else "false"
        if status == "false" and not geometry.valid.all():
            status = "unknown"
        return TriggerResult(
            self.name, status, tuple(followers), {"following_ids": followers}
        )
