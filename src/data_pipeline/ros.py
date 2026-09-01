
from contextlib import contextmanager
from typing import Optional

from mcap.reader import make_reader
from mcap_ros2.decoder import DecoderFactory
from data_pipeline.processing import Processing
            
            

class ROS2:
    def __init__(self, path: str, topic: str):
        self.path = path
        self.topic = topic

    @contextmanager
    def open_reader(self):
        with open(self.path, "rb") as stream:
            reader = make_reader(
                stream,
                decoder_factories=[DecoderFactory()],
            )
            yield reader

    def messages(
        self,
        start_ns: Optional[int] = None,
        end_ns: Optional[int] = None,
        cnt: Optional[int] = None,
    ) -> Processing:

        def iterator_factory():
            reader_kwargs = {
                "topics": [self.topic],
            }

            if start_ns is not None:
                reader_kwargs["start_time"] = start_ns

            if end_ns is not None:
                reader_kwargs["end_time"] = end_ns

            yielded = 0

            with self.open_reader() as reader:
                for _, _, _, message in reader.iter_decoded_messages(
                    **reader_kwargs
                ):
                    if cnt is not None and yielded >= cnt:
                        break

                    yielded += 1
                    yield message

        return Processing(iterator_factory)