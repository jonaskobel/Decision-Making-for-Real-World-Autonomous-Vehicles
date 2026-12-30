"""Transform extraction; composition belongs to state sampling."""

from ..types import BagMessage, ChannelUpdate
from .helpers import xyz, xyzw, stamp, update


class TransformExtractor:
    """TF channel producer. Args: None; static and dynamic edges stay separate."""

    topics = ("/tf", "/tf_static")
    provides = ("transforms.dynamic", "transforms.static")

    def extract(self, message: BagMessage) -> tuple[ChannelUpdate, ...]:
        """Extract edges.

        Args: message contains TFMessage.
        Returns: One update containing parent-from-child transformations.
        """

        static = message.topic == "/tf_static"
        edges = tuple(
            {
                "parent": t.header.frame_id,
                "child": t.child_frame_id,
                "source_ns": stamp(t.header.stamp),
                "received_ns": message.received_ns,
                "position": xyz(t.transform.translation),
                "orientation": xyzw(t.transform.rotation),
            }
            for t in message.data.transforms
        )
        return (update(self.provides[int(static)], message, edges, static),)
