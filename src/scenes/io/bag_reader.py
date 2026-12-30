"""Indexed MCAP streaming; independent of extraction and domain logic."""

from contextlib import ExitStack
from heapq import merge
from collections.abc import Iterator

from mcap.reader import make_reader

from ..types import BagMessage, SceneSource, TimeFrame
from .ros_decoder import RosDecoder


def ordered_records(
    reader, topics: tuple[str, ...], end_ns: int | None, file_index: int
):
    """Attach stable tie breakers to decoded records.

    Args: reader is an MCAP reader; topics/end_ns filter input; file_index breaks ties.
    Yields: Tuples ordered by receipt time, file index and per-file sequence.
    """

    records = reader.iter_decoded_messages(
        topics=topics, end_time=end_ns, log_time_order=True
    )
    for index, record in enumerate(records):
        yield (record.message.log_time, file_index, index, record)


class BagReader:
    """Read a recording. Args: source contains validated MCAP paths."""

    def __init__(self, source: SceneSource):
        """Store source. Args: source is a SceneSource. Returns: None."""
        self.source = source

    def topics(self) -> dict[str, str]:
        """Inspect recorded topic types. Returns: Mapping from topic to schema name."""

        result = {}
        for path in self.source.paths:
            with path.open("rb") as stream:
                summary = make_reader(stream).get_summary()

                if summary is None:
                    raise ValueError(f"Indexed MCAP summary required: {path}")

                for channel in summary.channels.values():
                    name = summary.schemas[channel.schema_id].name

                    if channel.topic in result and result[channel.topic] != name:
                        raise ValueError(f"Conflicting schemas for {channel.topic}")

                    result[channel.topic] = name
        return result

    def iter_messages(
        self, topics: tuple[str, ...], timeframe: TimeFrame
    ) -> Iterator[BagMessage]:
        """Stream selected messages including pre-window context.

        Args:
            topics: Exact selected ROS topics.
            timeframe: End is a hard limit; pre-start messages initialize context
                but must not trigger samples (enforced by ScenePipeline).
        Yields: BagMessage in receipt order. File handles close on generator.close().
        """

        if not topics:
            return

        with ExitStack() as stack:
            streams = []

            for index, path in enumerate(self.source.paths):
                stream = stack.enter_context(path.open("rb"))
                reader = make_reader(stream, decoder_factories=[RosDecoder()])
                streams.append(ordered_records(reader, topics, timeframe.end_ns, index))

            for sequence, (_, _, _, record) in enumerate(merge(*streams)):
                yield BagMessage(
                    record.channel.topic,
                    record.schema.name,
                    record.message.log_time,
                    sequence,
                    record.decoded_message,
                )
