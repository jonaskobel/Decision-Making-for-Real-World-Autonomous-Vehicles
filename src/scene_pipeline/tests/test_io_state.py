"""Real MCAP serialization, transform chains and marker lifecycle tests."""

from pathlib import Path
from tempfile import TemporaryDirectory
from dataclasses import replace
import struct
import unittest

import numpy as np
from mcap.writer import Writer
from mcap.records import Schema

from scene_pipeline.types import SceneSource, TimeFrame, ChannelUpdate
from scene_pipeline.io.bag_reader import BagReader
from scene_pipeline.io.ros_decoder import convert_legacy_schema
from scene_pipeline.state.store import StateStore
from scene_pipeline.state.history import TrackHistory
from scene_pipeline.state.sampling import lookup_transform
from scene_pipeline.analysis.geometry import corridor_overlap
from scene_pipeline.analysis.traffic import signal_state
from scene_pipeline.tests.fixtures import object_update, ego_update
from scene_pipeline.config import PipelineConfig, load_config
from scene_pipeline import ScenePipeline
from scene_pipeline.extraction.registry import ExtractorRegistry


def write_recording(path: Path, records) -> None:
    """Write a real indexed MCAP fixture.

    Args: path is destination; records is (receipt_ns, value) pairs.
    Returns: None.
    """
    with path.open("wb") as stream:
        writer = Writer(stream)
        writer.start(profile="ros2")
        schema = writer.register_schema("std_msgs/msg/Int32", "ros2msg", b"int32 data\n")
        channel = writer.register_channel("/test", "cdr", schema)
        for time, value in records:
            writer.add_message(channel, time, b"\x00\x01\x00\x00" + struct.pack("<i", value), time)
        writer.finish()


class IntSceneExtractor:
    """Translate real decoded Int32 test messages into ego/object observations."""

    topics = ("/test",)
    provides = ("ego.motion", "objects.tracked")

    def extract(self, message):
        """Build fixture state. Args: message holds a decoded speed. Returns: Updates."""
        time = message.received_ns
        return ego_update(time), object_update(time, speeds=[float(message.data.data)])


class ReaderTests(unittest.TestCase):
    """File merge and schema rejection tests."""

    def test_merge_and_half_open_end_with_pre_window_context(self):
        """Files are merged stably and the end is exclusive."""
        with TemporaryDirectory() as directory:
            paths = (Path(directory)/"a.mcap", Path(directory)/"b.mcap")
            write_recording(paths[0], [(10, 1), (30, 3)])
            write_recording(paths[1], [(20, 2), (30, 4), (40, 5)])
            reader = BagReader(SceneSource("merged", paths))
            messages = list(reader.iter_messages(("/test",), TimeFrame(20, 40)))
            self.assertEqual([m.data.data for m in messages], [1, 2, 3, 4])
            self.assertEqual(reader.topics(), {"/test": "std_msgs/msg/Int32"})

    def test_legacy_layout_change_is_rejected(self):
        """An incomplete or incompatible IDL message is not guessed."""
        schema = Schema(id=1, name="tier4_perception_msgs/msg/TrafficLightArray",
                        encoding="ros2idl", data=b"IDL: invalid")
        with self.assertRaises(ValueError):
            convert_legacy_schema(schema)

    def test_manual_sample_from_real_mcap_between_messages_and_before_end_bound(self):
        """Real decoding retains pre-window context and excludes future measurements."""
        with TemporaryDirectory() as directory:
            path = Path(directory) / "scene.mcap"
            records = [(10_000_000_000 + i * 100_000_000, 0 if i <= 50 else 3)
                       for i in range(61)]
            write_recording(path, records)
            config = PipelineConfig(
                require_camera=False, manual_timestamp_ns=15_050_000_000,
                timeframe=TimeFrame(15_000_000_000, 15_060_000_000),
            )
            pipeline = ScenePipeline(config, ExtractorRegistry((IntSceneExtractor(),)), plots=False)
            sample, = pipeline.iter_samples(path)
            self.assertEqual(sample.manifest["confirmation_time_ns"], "15050000000")
            self.assertEqual(sample.summary["objects"][0]["speed_mps"], 0.0)
            self.assertEqual(pipeline.message_count, 51)
            self.assertEqual(sample.manifest["run"]["missing_topics"], [config.camera_topic])

    def test_config_load_and_invalid_tick(self):
        """YAML loads typed sections and a sub-nanosecond tick cannot loop forever."""
        example = Path(__file__).parents[1] / "params" / "profile_orginal.yml"
        config = load_config(example)
        self.assertEqual(config.observation_duration_s, 5)
        self.assertEqual(config.stopped.radius_m, 40)
        with self.assertRaises(ValueError):
            PipelineConfig(tick_s=1e-12)


class StateTests(unittest.TestCase):
    """Temporal evidence and geometry validity tests."""

    def test_history_does_not_count_duplicate_stamps_or_gaps(self):
        """Repeated measurements and missing intervals do not lengthen standstill."""
        history = TrackHistory(60, .5)
        history.update(object_update(1_000_000_000))
        history.update(object_update(1_100_000_000, source_ns=1_000_000_000))
        self.assertEqual(history.motion_duration("track-0", 1_100_000_000, .3), 0)
        history.update(object_update(2_000_000_000))
        self.assertEqual(history.motion_duration("track-0", 2_000_000_000, .3), 0)
        history.update(object_update(2_100_000_000))
        self.assertAlmostEqual(history.motion_duration("track-0", 2_100_000_000, .3), .1)
        history.update(object_update(2_200_000_000, positions=()))
        self.assertIsNone(history.motion_duration("track-0", 2_200_000_000, .3))

    def test_history_uses_threshold_per_consumer(self):
        """Different trigger sensitivities can share the same raw motion history."""
        history = TrackHistory(60, .5)
        history.update(object_update(1_000_000_000, speeds=[.4]))
        history.update(object_update(1_100_000_000, speeds=[.4]))
        self.assertEqual(history.motion_duration("track-0", 1_100_000_000, .3), 0)
        self.assertAlmostEqual(history.motion_duration("track-0", 1_100_000_000, .5), .1)

    def test_tf_chain_uses_past_dynamic_edge(self):
        """Transform lookup composes a chain without using later measurements."""
        store = StateStore()
        edge = {"parent": "map", "child": "base", "source_ns": 100, "received_ns": 100,
                "position": (10,0,0), "orientation": (0,0,0,1)}
        store.update(ChannelUpdate("transforms.dynamic",100,None,"",(edge,)))
        later = dict(edge, source_ns=200, received_ns=200, position=(20,0,0))
        store.update(ChannelUpdate("transforms.dynamic",200,None,"",(later,)))
        static = dict(edge, parent="base", child="sensor", position=(2,0,0))
        store.update(ChannelUpdate("transforms.static",100,None,"",(static,),persistent=True))
        matrix = lookup_transform(store.snapshot(200), "sensor", "map", 150, .5)
        np.testing.assert_allclose(matrix[:3,3], [12,0,0])
        inverse = lookup_transform(store.snapshot(200), "map", "sensor", 150, .5)
        np.testing.assert_allclose(inverse @ matrix, np.eye(4))

    def test_marker_delete_and_expiry(self):
        """Empty arrays preserve markers; explicit delete and lifetime remove them."""
        store = StateStore()
        marker = {"namespace":"lane", "id":1, "action":0, "lifetime_ns":100}
        store.update(ChannelUpdate("lanes.markers",100,None,"",(marker,)))
        store.update(ChannelUpdate("lanes.markers",120,None,"",()))
        self.assertEqual(len(store.snapshot(150).get("lanes.markers").data), 1)
        self.assertEqual(len(store.snapshot(200).get("lanes.markers").data), 0)
        store.update(ChannelUpdate("lanes.markers",210,None,"",(dict(marker,lifetime_ns=0),)))
        store.update(ChannelUpdate("lanes.markers",220,None,"",(dict(marker,action=2),)))
        self.assertEqual(store.snapshot(220).get("lanes.markers").data, ())

    def test_footprint_can_overlap_when_center_is_outside(self):
        """Corridor occupation checks vehicle extent rather than only its centre."""
        positions = np.array([[10.,2.,0.],[10.,5.,0.]])
        overlap = corridor_overlap(positions, np.zeros(2), np.array([[4,2,1],[4,2,1]]),
                                   np.array([[0.,0.],[30.,0.]]), 1.5)
        np.testing.assert_array_equal(overlap, [True,False])

    def test_green_signal_requires_matching_lane_association(self):
        """A green signal somewhere in view does not imply permission for ego."""
        signals = ({"id":"42","schema":"group","elements":(
            {"color":3,"shape":1,"status":2,"confidence":1.0},)},)
        self.assertIsNone(signal_state(signals, None))
        self.assertIsNone(signal_state(signals, "43"))
        self.assertEqual(signal_state(signals, "42"), "green")


if __name__ == "__main__":
    unittest.main()
