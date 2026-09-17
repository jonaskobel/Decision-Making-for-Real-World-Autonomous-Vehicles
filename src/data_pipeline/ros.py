from collections import defaultdict
from collections.abc import Iterable
from contextlib import ExitStack, closing, contextmanager
from heapq import merge
from itertools import chain, islice
from os import PathLike, fspath
from typing import Any
from mcap.reader import make_reader
from data_pipeline.ros_decoder import EDGARDecoderFactory as DecoderFactory


BagPath = str | bytes | PathLike
BagPaths = BagPath | Iterable[BagPath]


class ROS2:
    @staticmethod
    def _validate_timestamps(start_ns, end_ns):
        if start_ns is not None and end_ns is not None and start_ns > end_ns:
            raise ValueError("start_ns must be <= end_ns.")

    @staticmethod
    def _group_processors_by_topic(extractors, *, with_record_time=False):
        """
        {
            "/localization/kinematic_state": [Ego, Ego_Class_2],
            "failure_modes": [FailureModeDetection],
        }
        """
        processors = defaultdict(list)

        for topic, feature in extractors.values():
            if not with_record_time:
                process = feature.process
            elif hasattr(feature, "process_record"):
                process = feature.process_record
            else:
                # Keep third-party process(message) extractors compatible.
                process = (
                    lambda message, timestamp_ns, callback=feature.process: callback(
                        message
                    )
                )
            processors[topic].append(process)

        return dict(processors)

    @staticmethod
    def _create_reader(stream, *, require_index):
        reader = make_reader(
            stream,
            decoder_factories=[DecoderFactory()],
        )

        if require_index:
            summary = reader.get_summary()

            if summary is None or not summary.chunk_indexes:
                raise ValueError(
                    "The MCAP file has no chunk indexes. "
                    "Set require_index=False to allow linear reading."
                )

        return reader

    @contextmanager
    def _open_decoded_messages(
        self,
        path: BagPaths,
        *,
        topics,
        start_ns,
        end_ns,
        require_index,
        log_time_order,
    ):
        """Open bags and hand the caller an iterator once, not once per message.

        Single files use the MCAP iterator directly. Disjoint recordings are
        chained chronologically; overlapping/unknown ranges require a heap merge.
        Equal timestamps retain input file order. Unsorted mode reads one file
        at a time in input order. Messages are not deduplicated.
        """
        paths = (path,) if isinstance(path, (str, bytes, PathLike)) else tuple(path)
        if not paths:
            raise ValueError("path must contain at least one MCAP file.")
        paths = tuple(fspath(item) for item in paths)

        def messages(reader):
            return reader.iter_decoded_messages(
                topics=topics,
                start_time=start_ns,
                end_time=end_ns,
                log_time_order=log_time_order,
            )

        if len(paths) == 1:
            with open(paths[0], "rb") as stream:
                yield messages(self._create_reader(stream, require_index=require_index))
            return

        if not log_time_order:
            def file_iterators():
                for file_path in paths:
                    with open(file_path, "rb") as stream:
                        reader = self._create_reader(stream, require_index=require_index)
                        yield messages(reader)

            with closing(file_iterators()) as iterators:
                yield chain.from_iterable(iterators)
            return

        with ExitStack() as stack:
            readers = [
                self._create_reader(
                    stack.enter_context(open(file_path, "rb")),
                    require_index=require_index,
                )
                for file_path in paths
            ]
            # Summaries are cached by the indexed MCAP reader. The full-file
            # bounds conservatively prove whether concatenation preserves order.
            ranges = []
            for index, reader in enumerate(readers):
                summary = reader.get_summary()
                stats = summary.statistics if summary else None
                if stats is None or not stats.message_count:
                    break
                ranges.append((stats.message_start_time, stats.message_end_time, index))

            ranges.sort()
            if len(ranges) == len(readers) and all(
                previous[1] < following[0]
                for previous, following in zip(ranges, ranges[1:])
            ):
                yield chain.from_iterable(
                    messages(readers[index]) for _, _, index in ranges
                )
            else:
                yield merge(
                    *(messages(reader) for reader in readers),
                    key=lambda item: item[2].log_time,
                )

    def ros_bag_extract(
        self,
        path: BagPaths,
        extractors: dict[str, tuple[str, Any]],
        *,
        start_ns=None,
        end_ns=None,
        require_index=True,
        log_time_order=True,
    ):
        """Process one path or an iterable of paths; finalize once across all files.

        The filter interval is [start_ns, end_ns). Topic extractors retain source
        stamps and receive log time as fallback for unstamped messages. This does
        not synchronize topics or turn a recording timestamp into sensor time.
        log_time_order=True merges all files chronologically; False preserves
        file order and each file's recording order. Use fresh extractors per call.
        """
        self._validate_timestamps(start_ns, end_ns)

        processors = self._group_processors_by_topic(extractors, with_record_time=True)
        empty_interval = start_ns is not None and start_ns == end_ns

        if processors and not empty_interval:
            with self._open_decoded_messages(
                path,
                topics=set(processors),
                start_ns=start_ns,
                end_ns=end_ns,
                require_index=require_index,
                log_time_order=log_time_order,
            ) as messages:
                for _, channel, record, message in messages:
                    for process in processors[channel.topic]:
                        process(message, record.log_time)

        return {name: feature.finalize() for name, (_, feature) in extractors.items()}

    def ros_bag_inspect(
        self,
        path: BagPaths,
        extractors: dict[str, tuple[str, Any]],
        *,
        cnt: int | None = 100,
        start_ns=None,
        end_ns=None,
        require_index=True,
        log_time_order=True,
    ):
        """
        Yield (channel, decoded_message) from one path or an iterable of paths.

        cnt limits messages across all selected topics and files together.
        None means unlimited; 0 yields no messages.
        Features are not processed or finalized.
        Time filtering uses [start_ns, end_ns) in every file. log_time_order=True
        merges files by log time; False reads them in input order. Close the
        returned generator when stopping early (e.g. with contextlib.closing).
        """
        self._validate_timestamps(start_ns, end_ns)

        if cnt is not None:
            if not isinstance(cnt, int):
                raise TypeError("cnt must be an integer or None.")
            if cnt < 0:
                raise ValueError("cnt must be >= 0.")

        topics = {topic for topic, _ in extractors.values()}
        empty_interval = start_ns is not None and start_ns == end_ns

        if not topics or empty_interval or cnt == 0:
            return

        with self._open_decoded_messages(
            path,
            topics=topics,
            start_ns=start_ns,
            end_ns=end_ns,
            require_index=require_index,
            log_time_order=log_time_order,
        ) as messages:
            for _, channel, _, message in islice(messages, cnt):
                yield channel, message

    @staticmethod
    def _flatten_message(message):

        from array import array
        from collections.abc import Mapping

        """Flatten nested ROS fields into dotted column names."""
        result = {}
        scalar_types = (str, bytes, bool, int, float, type(None))

        def visit(value, path):
            if isinstance(value, scalar_types):
                result[path] = value
                return

            if isinstance(value, array):
                result[path] = value.tolist()
                return

            if isinstance(value, (list, tuple)):
                if all(isinstance(item, scalar_types) for item in value):
                    result[path] = list(value)
                else:
                    for index, item in enumerate(value):
                        visit(item, f"{path}[{index}]")
                return

            if isinstance(value, Mapping):
                fields = value.items()

            elif hasattr(value, "get_fields_and_field_types"):
                fields = (
                    (name, getattr(value, name))
                    for name in value.get_fields_and_field_types()
                )

            elif hasattr(value, "__slots__"):
                names = value.__slots__
                if isinstance(names, str):
                    names = (names,)

                fields = (
                    (name, getattr(value, name))
                    for name in names
                    if name not in {"__dict__", "__weakref__"}
                )

            elif hasattr(value, "__dict__"):
                fields = vars(value).items()

            else:
                raise TypeError(
                    f"Unsupported value at {path!r}: " f"{type(value).__name__}"
                )

            for name, item in fields:
                child_path = f"{path}.{name}" if path else str(name)
                visit(item, child_path)

        visit(message, "")
        return result

    def ros_bag_to_pandas(
        self,
        path: BagPaths,
        extractors,
        *,
        cnt: int | None = 100,
        start_ns=None,
        end_ns=None,
        require_index=True,
        log_time_order=True,
    ):

        """Flatten messages from one path or an iterable into a single DataFrame.

        cnt limits rows across all files. t_s is relative to the first returned
        message across all files. Time filtering uses [start_ns, end_ns).
        log_time_order=True merges by log time; False reads files in input order.
        extractors maps names to topic strings, as in single-file calls.
        """

        import pandas as pd
        self._validate_timestamps(start_ns, end_ns)

        if cnt is not None:
            if not isinstance(cnt, int):
                raise TypeError("cnt must be an integer or None.")
            if cnt < 0:
                raise ValueError("cnt must be >= 0.")

        topics = {topic for topic in extractors.values()}
        metadata_columns = ["time_ns", "t_s", "topic"]

        empty_interval = start_ns is not None and start_ns == end_ns

        if not topics or empty_interval or cnt == 0:
            return pd.DataFrame(columns=metadata_columns)

        rows = []
        first_time_ns = None

        with self._open_decoded_messages(
            path,
            topics=topics,
            start_ns=start_ns,
            end_ns=end_ns,
            require_index=require_index,
            log_time_order=log_time_order,
        ) as messages:
            for _, channel, record, message in islice(messages, cnt):
                time_ns = record.log_time

                if first_time_ns is None:
                    first_time_ns = time_ns

                fields = self._flatten_message(message)

                conflicts = fields.keys() & set(metadata_columns)
                if conflicts:
                    raise ValueError(
                        f"Message fields conflict with metadata: {conflicts}"
                    )

                rows.append(
                    {
                        "time_ns": time_ns,
                        "t_s": (time_ns - first_time_ns) / 1_000_000_000,
                        "topic": channel.topic,
                        **fields,
                    }
                )

        if not rows:
            return pd.DataFrame(columns=metadata_columns)

        return pd.DataFrame.from_records(rows).convert_dtypes()
