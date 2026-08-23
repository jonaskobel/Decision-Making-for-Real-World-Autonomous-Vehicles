from contextlib import contextmanager
from io import BytesIO
from operator import attrgetter
from pathlib import Path
from typing import Any, Callable, Iterator, Optional

import cv2
import numpy as np
from PIL import Image
from mcap.reader import make_reader
from mcap_ros2.decoder import DecoderFactory


class Processing:
    def __init__(
        self,
        iterator_factory: Callable[[], Iterator[Any]],
    ):
        self._iterator_factory = iterator_factory

    def __iter__(self) -> Iterator[Any]:
        return self._iterator_factory()

    def extract(
        self,
        cnt: Optional[int] = None,
        attributes: Optional[tuple[str, ...]] = None,
        start_ns: Optional[int] = None,
        end_ns: Optional[int] = None,
    ) -> Iterator[Any]:

        getter = attrgetter(*attributes) if attributes else None
        yielded = 0

        for message in self:
            if start_ns is not None or end_ns is not None:
                stamp = message.header.stamp
                timestamp_ns = (
                    stamp.sec * 1_000_000_000
                    + stamp.nanosec
                )

                if start_ns is not None and timestamp_ns < start_ns:
                    continue

                if end_ns is not None and timestamp_ns > end_ns:
                    continue

            if cnt is not None and yielded >= cnt:
                break

            yielded += 1

            if getter is None:
                yield message
            else:
                yield getter(message)

    def generate_video(
        self,
        path: str,
        fps: float = 30,
        cnt: Optional[int] = None,
        start_ns: Optional[int] = None,
        end_ns: Optional[int] = None,
    ) -> None:

        writer = None

        try:
            messages = self.extract(
                cnt=cnt,
                start_ns=start_ns,
                end_ns=end_ns,
            )

            for message in messages:
                encoded_image = np.frombuffer(
                    bytes(message.data),
                    dtype=np.uint8,
                )

                frame = cv2.imdecode(
                    encoded_image,
                    cv2.IMREAD_COLOR,
                )

                if frame is None:
                    continue

                if writer is None:
                    height, width = frame.shape[:2]

                    writer = cv2.VideoWriter(
                        path,
                        cv2.VideoWriter_fourcc(*"mp4v"),
                        fps,
                        (width, height),
                    )

                writer.write(frame)

        finally:
            if writer is not None:
                writer.release()


    def extract_last_image(
        self,
        path: str = "last_image.png",
        cnt: Optional[int] = None,
        start_ns: Optional[int] = None,
        end_ns: Optional[int] = None,
    ) -> Optional[Image.Image]:

        last_data = None

        for message in self.extract(
            cnt=cnt,
            start_ns=start_ns,
            end_ns=end_ns,
        ):
            last_data = message.data

        if last_data is None:
            return None

        with Image.open(BytesIO(bytes(last_data))) as decoded:
            image = decoded.copy()

        image.save(
            Path(path),
            format="PNG",
        )
        
        return image