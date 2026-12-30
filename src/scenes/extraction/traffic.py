"""Ampel observations and planner factors; never infer route permissions here."""

from ..types import BagMessage, ChannelUpdate
from .helpers import xyz, xyzw, number, update

SIGNALS = "/perception/traffic_light_recognition/traffic_signals"
FRONT = (
    "/perception/traffic_light_recognition/frontcenter/classification/traffic_signals"
)
LONG = "/perception/traffic_light_recognition/frontcenter_long/classification/traffic_signals"
FACTORS = "/api/planning/velocity_factors"


def extract_signals(message, grouped: bool) -> tuple:
    """Extract raw signal enums and confidence without merging incompatible schemas.

    Args: message is a signal array; grouped selects TrafficLightGroupArray.
    Returns: Signal dictionaries retaining each element.
    """

    signals = message.traffic_light_groups if grouped else message.signals
    id_field = "traffic_light_group_id" if grouped else "traffic_light_id"
    result = []
    for signal in signals:
        elements = tuple(
            {
                "color": number(e.color),
                "shape": number(e.shape),
                "status": number(e.status),
                "confidence": float(e.confidence),
            }
            for e in signal.elements
        )
        result.append(
            {
                "id": str(getattr(signal, id_field)),
                "elements": elements,
                "schema": "group" if grouped else "legacy",
                "type": None if grouped else number(signal.traffic_light_type),
            }
        )
    return tuple(result)


def extract_factors(message) -> tuple:
    """Extract planner-reported reference points.

    Args: message is VelocityFactorArray.
    Returns: Factors with their original behavior, distance, pose and status.
    """
    return tuple(
        {
            "behavior": f.behavior,
            "distance_m": float(f.distance),
            "status": number(f.status),
            "detail": f.detail,
            "sequence": getattr(f, "sequence", ""),
            "position": xyz(f.pose.position),
            "orientation": xyzw(f.pose.orientation),
        }
        for f in message.factors
    )


class TrafficExtractor:
    """Traffic channels. Args: None; each source remains separately identifiable."""

    topics = (SIGNALS, FRONT, LONG, FACTORS)
    provides = (
        "traffic.signals",
        "traffic.front",
        "traffic.long",
        "traffic.planning_factors",
    )

    def extract(self, message: BagMessage) -> tuple[ChannelUpdate, ...]:
        """Project one signal/factor array.

        Args: message belongs to topics.
        Returns: One update; empty arrays clear previous observations.
        """
        index = self.topics.index(message.topic)
        if message.topic == FACTORS:
            data = extract_factors(message.data)
        else:
            data = extract_signals(message.data, message.topic == SIGNALS)
        return (update(self.provides[index], message, data),)
