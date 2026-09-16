from collections import defaultdict
from itertools import islice

from mcap.reader import make_reader
from data_pipeline.ros_decoder import EDGARDecoderFactory as DecoderFactory


class ROS2:
    @staticmethod
    def _validate_timestamps(start_ns, end_ns):
        if (
            start_ns is not None
            and end_ns is not None
            and start_ns > end_ns
        ):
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
                process = lambda message, timestamp_ns, callback=feature.process: callback(message)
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

    def ros_bag_extract(
        self,
        path,
        extractors,
        *,
        start_ns=None,
        end_ns=None,
        require_index=True,
        log_time_order=True,
    ):
        """Process messages selected by MCAP log time and finalize each extractor.

        The filter interval is [start_ns, end_ns). Topic extractors retain source
        stamps and receive log time as fallback for unstamped messages. This does
        not synchronize topics or turn a recording timestamp into sensor time.
        """
        self._validate_timestamps(start_ns, end_ns)

        processors = self._group_processors_by_topic(extractors, with_record_time=True)
        empty_interval = (
            start_ns is not None and start_ns == end_ns
        )

        if processors and not empty_interval:
            with open(path, "rb") as stream:
                reader = self._create_reader(
                    stream,
                    require_index=require_index,
                )

                messages = reader.iter_decoded_messages(
                    topics=set(processors),
                    start_time=start_ns,
                    end_time=end_ns,
                    log_time_order=log_time_order,
                )

                for _, channel, record, message in messages:
                    for process in processors[channel.topic]:
                        process(message, record.log_time)

        return {
            name: feature.finalize()
            for name, (_, feature) in extractors.items()
        }

    def ros_bag_inspect(
        self,
        path,
        extractors,
        *,
        cnt: int | None = 100,
        start_ns=None,
        end_ns=None,
        require_index=True,
        log_time_order=True,
    ):
        """
        Yield (channel, decoded_message) for debugging.

        cnt limits messages across all selected topics.
        None means unlimited; 0 yields no messages.
        Features are not processed or finalized.
        """
        self._validate_timestamps(start_ns, end_ns)

        if cnt is not None:
            if not isinstance(cnt, int):
                raise TypeError("cnt must be an integer or None.")
            if cnt < 0:
                raise ValueError("cnt must be >= 0.")

        topics = {
            topic
            for topic, _ in extractors.values()
        }
        empty_interval = (
            start_ns is not None and start_ns == end_ns
        )

        if not topics or empty_interval or cnt == 0:
            return

        with open(path, "rb") as stream:
            reader = self._create_reader(
                stream,
                require_index=require_index,
            )

            messages = reader.iter_decoded_messages(
                topics=topics,
                start_time=start_ns,
                end_time=end_ns,
                log_time_order=log_time_order,
            )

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
                    f"Unsupported value at {path!r}: "
                    f"{type(value).__name__}"
                )

            for name, item in fields:
                child_path = f"{path}.{name}" if path else str(name)
                visit(item, child_path)

        visit(message, "")
        return result

    def ros_bag_to_pandas(
        self,
        path,
        extractors,
        *,
        cnt: int | None = 100,
        start_ns=None,
        end_ns=None,
        require_index=True,
        log_time_order=True,
    ):

        import pandas as pd
        """Return up to cnt messages with flattened fields."""
        self._validate_timestamps(start_ns, end_ns)

        if cnt is not None:
            if not isinstance(cnt, int):
                raise TypeError("cnt must be an integer or None.")
            if cnt < 0:
                raise ValueError("cnt must be >= 0.")

        topics = {topic for topic in extractors.values()}
        metadata_columns = ["time_ns", "t_s", "topic"]

        empty_interval = (
            start_ns is not None and start_ns == end_ns
        )

        if not topics or empty_interval or cnt == 0:
            return pd.DataFrame(columns=metadata_columns)

        rows = []
        first_time_ns = None

        with open(path, "rb") as stream:
            reader = self._create_reader(
                stream,
                require_index=require_index,
            )

            messages = reader.iter_decoded_messages(
                topics=topics,
                start_time=start_ns,
                end_time=end_ns,
                log_time_order=log_time_order,
            )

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

                rows.append({
                    "time_ns": time_ns,
                    "t_s": (time_ns - first_time_ns) / 1_000_000_000,
                    "topic": channel.topic,
                    **fields,
                })

        if not rows:
            return pd.DataFrame(columns=metadata_columns)

        return pd.DataFrame.from_records(rows).convert_dtypes()
