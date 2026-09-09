from data_pipeline.processing import Processing
from mcap.reader import make_reader
from mcap_ros2.decoder import DecoderFactory


class ROS2:
    def __init__(self, path, topic):
        self.path = path
        self.topic = topic

    def messages(
        self,
        *,
        start_ns=None,
        end_ns=None,
        require_index=True,
    ):
        if (
            start_ns is not None
            and end_ns is not None
            and end_ns < start_ns
        ):
            raise ValueError("Das Ende liegt vor dem Start.")

        def iterator_factory():
            if start_ns is not None and start_ns == end_ns:
                return

            with open(self.path, "rb") as stream:
                reader = make_reader(
                    stream,
                    decoder_factories=[DecoderFactory()],
                )

                if require_index:
                    summary = reader.get_summary()

                    if summary is None or not summary.chunk_indexes:
                        raise ValueError(
                            "Die MCAP-Datei besitzt keine Chunk-Indizes. "
                            "require_index=False erlaubt lineares Lesen."
                        )

                for _, _, _, message in reader.iter_decoded_messages(
                    topics=[self.topic],
                    start_time=start_ns,
                    end_time=end_ns,
                    log_time_order=True,
                ):
                    yield message

        return Processing(iterator_factory)
