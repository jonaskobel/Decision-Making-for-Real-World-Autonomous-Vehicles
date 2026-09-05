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
import pandas as pd


class FeatureProcessing:
    def __init__(self, iterator_factory):
        self._iterator_factory = iterator_factory

    def __iter__(self):
        return self._iterator_factory()

    def to_pd(self):
        return pd.DataFrame.from_records(list(self))


class Processing:
    def __init__(
        self,
        iterator_factory: Callable[[], Iterator[Any]],
    ):
        self._iterator_factory = iterator_factory
        self._first_timestamp_ns: Optional[int] = None
        self._last_timestamp_ns: Optional[int] = None

    def __iter__(self) -> Iterator[Any]:
        return self._iterator_factory()

    @staticmethod
    def _timestamp_ns(message: Any) -> int:
        """Zeitstempel verschiedener ROS-Nachrichten auslesen."""

        header = getattr(message, "header", None)

        if header is not None and hasattr(header, "stamp"):
            stamp = header.stamp
        elif hasattr(message, "stamp"):
            stamp = message.stamp
        else:
            raise AttributeError(
                f"{type(message).__name__} besitzt weder "
                "'header.stamp' noch 'stamp'."
            )

        return (
            int(stamp.sec) * 1_000_000_000
            + int(stamp.nanosec)
        )

    def feature_extraction(self, features):
        def iterator_factory():
            processor = features() if isinstance(features, type) else features

            process = (
                processor.process
                if hasattr(processor, "process")
                else processor
            )

            for message in self:
                result = process(message)

                if result is not None:
                    yield result

        return FeatureProcessing(iterator_factory)

    def feature_aggregation(self, features):
        processor = (
            features()
            if isinstance(features, type)
            else features
        )

        for message in self:
            processor.process(message)

        return processor.finalize()


    def extract(
        self,
        cnt: Optional[int] = None,
        attributes: Optional[tuple[str, ...]] = None,
        start_ns: Optional[int] = None,
        end_ns: Optional[int] = None,
    ) -> Iterator[Any]:

        getter = attrgetter(*attributes) if attributes else None
        yielded = 0
        self._last_timestamp_ns = None

        for message in self:

            timestamp_ns = self._timestamp_ns(message)

            if start_ns is not None and timestamp_ns < start_ns:
                continue

            if end_ns is not None and timestamp_ns > end_ns:
                continue

            if yielded == 0: 
                self._first_timestamp_ns = timestamp_ns

            yielded += 1

            self._last_timestamp_ns = timestamp_ns

            if getter is None:
                yield message
            else:
                yield getter(message)

            if cnt is not None and yielded >= cnt:
                break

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

    def to_pd(
        self,
        attributes: Optional[tuple[str, ...]] = None,
        cnt: Optional[int] = None,
        start_ns: Optional[int] = None,
        end_ns: Optional[int] = None,
    ) -> pd.DataFrame:

        def flatten_message(
            value: Any,
            prefix: str = "",
        ) -> dict[str, Any]:
            """ROS-Nachrichten, Arrays und Listen rekursiv auflösen."""

            if isinstance(value, (list, tuple)):
                result: dict[str, Any] = {}

                if not value:
                    return {prefix: []}

                for index, item in enumerate(value):
                    result.update(
                        flatten_message(
                            item,
                            prefix=f"{prefix}[{index}]",
                        )
                    )

                return result

            slots = getattr(value, "__slots__", None)

            if not slots:
                return {prefix: value}

            result: dict[str, Any] = {}

            for field in slots:
                field_value = getattr(value, field)
                field_name = (
                    f"{prefix}.{field}"
                    if prefix
                    else field
                )

                result.update(
                    flatten_message(
                        field_value,
                        prefix=field_name,
                    )
                )

            return result

        getters = (
            {
                attribute: attrgetter(attribute)
                for attribute in attributes
            }
            if attributes is not None
            else None
        )

        rows: list[dict[str, Any]] = []
        t0_ns: Optional[int] = None

        for message in self.extract(
            cnt=cnt,
            start_ns=start_ns,
            end_ns=end_ns,
        ):
            timestamp_ns = self._timestamp_ns(message)

            if t0_ns is None:
                t0_ns = timestamp_ns

            row: dict[str, Any] = {
                "time_ns": timestamp_ns,
                "t_s": (timestamp_ns - t0_ns) / 1e9,
            }

            if getters is None:
                # Alle Felder rekursiv übernehmen
                row.update(flatten_message(message))
            else:
                # Nur ausgewählte Felder übernehmen
                for name, getter in getters.items():
                    try:
                        row[name] = getter(message)
                    except AttributeError as error:
                        available = getattr(message, "__slots__", ())
                        raise AttributeError(
                            f"Das Feld {name!r} existiert nicht. "
                            f"Vorhandene Felder: {available}"
                        ) from error

            rows.append(row)

        dataframe = pd.DataFrame.from_records(rows)

        if dataframe.empty:
            columns = [
                "time_ns",
                "t_s",
                *(attributes or ()),
            ]
            return pd.DataFrame(columns=columns)

        return dataframe


    def extract_first_timestamp(self, readable=False) -> Optional[int]:

        if not readable: 
            return self._first_timestamp_ns
        else: 
            return pd.Timestamp(
                self._first_timestamp_ns,
                unit="ns",
                tz="UTC",
            ).isoformat(
                sep=" ",
                timespec="nanoseconds",
            )

    def extract_last_timestamp(self, readable=False) -> Optional[int]:

        if not readable: 
            return self._last_timestamp_ns
        else: 
            return pd.Timestamp(
                self._last_timestamp_ns,
                unit="ns",
                tz="UTC",
            ).isoformat(
                sep=" ",
                timespec="nanoseconds",
            )

