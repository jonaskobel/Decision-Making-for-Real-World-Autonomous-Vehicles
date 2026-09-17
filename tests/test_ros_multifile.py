"""Exercise multi-file reading with small, real ROS2 MCAP recordings."""

import builtins
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

from mcap.writer import Writer as RawWriter
from mcap_ros2.writer import Writer

from data_pipeline.feature_extraction.extractor import TopicFeatureExtractor
from data_pipeline.ros import ROS2


NS = 1_000_000_000
TOPIC = "/test"


class Collector:
    """Legacy process(message) extractor that rejects premature finalization."""

    def __init__(self):
        self.values = []
        self.finalize_calls = 0

    def process(self, message):
        if self.finalize_calls:
            raise AssertionError("Processing after finalize")
        self.values.append(message.data)

    def finalize(self):
        self.finalize_calls += 1
        return tuple(self.values)


class ROSMultiFileTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.first = self.root / "first.mcap"
        self.second = self.root / "second.mcap"
        # Physical order is deliberately different from timestamp order.
        # Both files reuse schema/channel IDs but have different message types.
        self.write_bag(self.first, [(5, 50), (1, 10), (3, 30)], "Int32", "int32")
        self.write_bag(self.second, [(4, 40), (2, 20), (3, 31)], "Int64", "int64")
        self.paths = (self.first, self.second)
        self.ros = ROS2()
        self.opened = []
        real_open = builtins.open

        def track_open(*args, **kwargs):
            stream = real_open(*args, **kwargs)
            self.opened.append(stream)
            return stream

        patcher = patch("data_pipeline.ros.open", side_effect=track_open, create=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    @staticmethod
    def write_bag(path, samples, type_name, field_type):
        with path.open("wb") as stream, Writer(stream) as writer:
            schema = writer.register_msgdef(f"std_msgs/msg/{type_name}", f"{field_type} data")
            for timestamp, value in samples:
                writer.write_message(TOPIC, schema, {"data": value}, log_time=timestamp * NS)
            writer.write_message(
                "/other", schema, {"data": -1},
                log_time=min(timestamp for timestamp, _ in samples) * NS,
            )

    def inspect(self, paths=None, **kwargs):
        return [
            message.data
            for _, message in self.ros.ros_bag_inspect(
                self.paths if paths is None else paths,
                {"test": (TOPIC, None)},
                **kwargs,
            )
        ]

    def assert_files_closed(self):
        self.assertTrue(self.opened)
        self.assertTrue(all(stream.closed for stream in self.opened))

    def test_sorted_merge_with_ties_and_different_schemas(self):
        self.assertEqual(self.inspect(), [10, 20, 30, 31, 40, 50])
        self.assertEqual(self.inspect(reversed(self.paths)), [10, 20, 31, 30, 40, 50])
        self.assert_files_closed()

    def test_unsorted_preserves_file_and_record_order(self):
        self.assertEqual(self.inspect(log_time_order=False), [50, 10, 30, 40, 20, 31])
        self.assertEqual(self.inspect(log_time_order=False, cnt=4), [50, 10, 30, 40])
        self.assert_files_closed()

    def test_disjoint_files_are_sorted_even_when_paths_are_reversed(self):
        later = self.root / "later.mcap"
        self.write_bag(later, [(8, 80), (6, 60)], "Int64", "int64")
        paths = (later, self.first)
        expected = [10, 30, 50, 60, 80]
        self.assertEqual(self.inspect(paths), expected)
        self.assertEqual(self.inspect(paths, cnt=4), expected[:4])
        self.assertEqual(self.inspect(paths, start_ns=5 * NS, end_ns=8 * NS), [50, 60])
        result = self.ros.ros_bag_extract(paths, {"test": (TOPIC, Collector())})
        self.assertEqual(list(result["test"]), expected)
        frame = self.ros.ros_bag_to_pandas(paths, {"test": TOPIC}, cnt=None)
        self.assertEqual(frame["data"].tolist(), expected)
        self.assertEqual(frame["t_s"].tolist(), [0, 2, 4, 5, 7])
        self.assert_files_closed()

    def test_touching_file_ranges_keep_input_order_at_equal_timestamps(self):
        later = self.root / "later.mcap"
        self.write_bag(later, [(8, 80), (5, 51)], "Int64", "int64")
        self.assertEqual(self.inspect((later, self.first)), [10, 30, 51, 50, 80])
        self.assert_files_closed()

    def test_missing_statistics_falls_back_to_sorted_merge(self):
        create_reader = self.ros._create_reader

        def without_statistics(stream, **kwargs):
            reader = create_reader(stream, **kwargs)
            reader.get_summary().statistics = None
            return reader

        with patch.object(self.ros, "_create_reader", side_effect=without_statistics):
            self.assertEqual(self.inspect(), [10, 20, 30, 31, 40, 50])
        self.assert_files_closed()

    def test_single_path_string_and_pathlike_remain_supported(self):
        for path in (self.first, str(self.first), [self.first]):
            with self.subTest(path=path):
                self.assertEqual(self.inspect(path), [10, 30, 50])

    def test_inspect_global_limit_and_half_open_time_window(self):
        self.assertEqual(self.inspect(start_ns=2 * NS, end_ns=4 * NS, cnt=None), [20, 30, 31])
        self.assertEqual(self.inspect(cnt=4), [10, 20, 30, 31])
        self.assert_files_closed()

    def test_extract_finalizes_once_and_preserves_record_time(self):
        legacy = Collector()
        feature = TopicFeatureExtractor({"data": "data"})
        with patch.object(feature, "finalize", wraps=feature.finalize) as finalize:
            result = self.ros.ros_bag_extract(
                self.paths,
                {"legacy": (TOPIC, legacy), "feature": (TOPIC, feature)},
                start_ns=2 * NS,
                end_ns=5 * NS,
            )
        self.assertEqual(result["legacy"], (20, 30, 31, 40))
        self.assertEqual(legacy.finalize_calls, 1)
        finalize.assert_called_once_with()
        self.assertEqual(result["feature"].timestamps_ns.tolist(), [2 * NS, 3 * NS, 3 * NS, 4 * NS])
        self.assertEqual(result["feature"].timestamp_sources, ("log_time",) * 4)
        self.assert_files_closed()

    def test_pandas_global_limit_time_origin_and_columns(self):
        frame = self.ros.ros_bag_to_pandas(
            self.paths, {"test": TOPIC}, cnt=3, start_ns=2 * NS, end_ns=5 * NS
        )
        self.assertEqual(frame["data"].tolist(), [20, 30, 31])
        self.assertEqual(frame["time_ns"].tolist(), [2 * NS, 3 * NS, 3 * NS])
        self.assertEqual(frame["t_s"].tolist(), [0, 1, 1])
        self.assertEqual(frame["topic"].tolist(), [TOPIC] * 3)
        self.assertEqual(list(frame.columns), ["time_ns", "t_s", "topic", "data"])
        self.assert_files_closed()

    def test_extract_and_pandas_support_single_and_unsorted_inputs(self):
        for path, ordered, expected in (
            (str(self.first), True, [10, 30, 50]),
            (self.paths, False, [50, 10, 30, 40, 20, 31]),
        ):
            with self.subTest(path=path, ordered=ordered):
                result = self.ros.ros_bag_extract(
                    path, {"test": (TOPIC, Collector())}, log_time_order=ordered
                )
                self.assertEqual(list(result["test"]), expected)
                frame = self.ros.ros_bag_to_pandas(
                    path, {"test": TOPIC}, cnt=None, log_time_order=ordered
                )
                self.assertEqual(frame["data"].tolist(), expected)

    def test_zero_limit_and_empty_window_do_not_open_files(self):
        self.assertEqual(self.inspect(cnt=0), [])
        self.assertEqual(self.inspect(start_ns=3, end_ns=3), [])
        frame = self.ros.ros_bag_to_pandas(self.paths, {"test": TOPIC}, cnt=0)
        self.assertEqual(list(frame.columns), ["time_ns", "t_s", "topic"])
        self.assertTrue(frame.empty)
        legacy = Collector()
        self.assertEqual(
            self.ros.ros_bag_extract(self.paths, {"test": (TOPIC, legacy)}, start_ns=3, end_ns=3),
            {"test": ()},
        )
        self.assertEqual(legacy.finalize_calls, 1)
        self.assertEqual(self.opened, [])

    def test_missing_topic_returns_empty_results(self):
        self.assertEqual(list(self.ros.ros_bag_inspect(self.paths, {"x": ("/missing", None)})), [])
        frame = self.ros.ros_bag_to_pandas(self.paths, {"x": "/missing"})
        self.assertTrue(frame.empty)
        self.assert_files_closed()

    def test_close_inspection_early_closes_all_files(self):
        for ordered in (True, False):
            iterator = self.ros.ros_bag_inspect(
                self.paths, {"test": (TOPIC, None)}, log_time_order=ordered
            )
            next(iterator)
            iterator.close()
            self.assert_files_closed()

    def test_missing_second_file_closes_first(self):
        with self.assertRaises(FileNotFoundError):
            self.inspect([self.first, self.root / "missing.mcap"])
        self.assert_files_closed()

    def test_extractor_failure_closes_files_without_finalizing(self):
        legacy = Collector()
        with patch.object(legacy, "process", side_effect=RuntimeError("failed")):
            with self.assertRaisesRegex(RuntimeError, "failed"):
                self.ros.ros_bag_extract(self.paths, {"test": (TOPIC, legacy)})
        self.assertEqual(legacy.finalize_calls, 0)
        self.assert_files_closed()

    def test_index_requirement_applies_to_every_file(self):
        unindexed = self.root / "unindexed.mcap"
        with unindexed.open("wb") as stream:
            writer = RawWriter(stream, use_chunking=False)
            writer.start(profile="ros2")
            schema = writer.register_schema("std_msgs/msg/Int32", "ros2msg", b"int32 data")
            channel = writer.register_channel(TOPIC, "cdr", schema)
            writer.add_message(channel, 2 * NS, b"\x00\x01\x00\x00" + struct.pack("<i", 20), 2 * NS)
            writer.finish()
        for ordered in (True, False):
            with self.subTest(ordered=ordered):
                with self.assertRaisesRegex(ValueError, "no chunk indexes"):
                    self.inspect([self.first, unindexed], log_time_order=ordered)
                expected = [10, 20, 30, 50] if ordered else [50, 10, 30, 20]
                self.assertEqual(
                    self.inspect([self.first, unindexed], require_index=False, log_time_order=ordered),
                    expected,
                )
        self.assert_files_closed()

    def test_invalid_inputs_fail(self):
        for kwargs, error in (({"cnt": -1}, ValueError), ({"cnt": 1.5}, TypeError),
                              ({"start_ns": 2, "end_ns": 1}, ValueError)):
            with self.subTest(kwargs=kwargs), self.assertRaises(error):
                self.inspect(**kwargs)
        with self.assertRaises(ValueError):
            self.inspect([])
        with self.assertRaises(TypeError):
            self.inspect([self.first, 123])
        self.assertEqual(self.opened, [])


if __name__ == "__main__":
    main()
