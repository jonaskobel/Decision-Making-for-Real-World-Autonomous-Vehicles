"""Optional semantic map boundary; missing maps never imply permission."""

from ..types import SceneState


class UnknownMapProvider:
    """Default map provider. Args: None; returns explicit unknown map relationships."""

    def context(self, state: SceneState) -> dict:
        """Return absent map facts.

        Args: state is accepted for interface compatibility.
        Returns: Route, lane and intersection values with null semantics.
        """
        return {
            "route": {
                "direction": None,
                "number_of_total_lanes": None,
                "number_of_lanes_in_same_direction": None,
                "left_lane_available": None,
            },
            "left_lane": {
                "same_direction": None,
                "legal_for_ego": None,
                "clear_to_stop_line": None,
                "rear_gap_safe": None,
                "predicted_conflict": None,
            },
            "intersection": {"present": None, "distance_m": None},
            "object_lanes": {},
            "signal_group_id": None,
            "distance_to_stop_line_m": None,
            "available": False,
        }
