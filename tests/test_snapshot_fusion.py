"""Portable synthetic tests: no EDGAR data, ROS installation or model downloads."""
from copy import deepcopy
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch
import json
import math
import numpy as np
from PIL import Image
from mcap_ros2.writer import Writer

from data_pipeline.fusion import (
    NS, TOPICS, Sample, SnapshotWindow, FusionConfig, fuse_snapshot, json_safe,
)
from data_pipeline.fusion_geometry import footprint, path_xy, corridor_overlap, clip_path
from data_pipeline.snapshot_fusion import (
    bag_inventory, normalize_paths, resolve_window, load_snapshot, export_snapshot,
    extract_llm_snapshot,
)
from data_pipeline.feature_extraction import EXTRACTORS


def pose(x=0., y=0., yaw=0.):
    return {"position":{"x":x,"y":y,"z":0.},
            "orientation":{"x":0.,"y":0.,"z":math.sin(yaw/2),"w":math.cos(yaw/2)}}


def actor(uid="track-a", x=10., y=0., speed=0., stationary=True):
    return {"object_id":uid,"pose":pose(x,y),"speed_xy_mps":speed,
            "is_stationary_reported":stationary,"orientation_availability":2,
            "classification":({"label":2,"probability":.9},),
            "shape":{"type":0,"dimensions_m":{"x":4.,"y":2.,"z":2.},"footprint":()}}


def sample(t=9.9, frame="map", source=None, **data):
    return Sample(round(t*NS),round((t if source is None else source)*NS),frame,data)


def marker(x=10., y=0., mid="99", ns="obstacles_to_stop", action=0,
           stamp=9.9, frame="map", lifetime=0):
    return {"header":{"stamp_ns":round(stamp*NS),"frame_id":frame},
            "namespace":ns,"id":mid,"action":action,"pose":pose(x,y),
            "lifetime_ns":lifetime,"text":""}


def scene(objects=None):
    objects=[actor()] if objects is None else objects
    return SnapshotWindow(5*NS,10*NS,5*NS,{
        "ego":[sample(position_x=0.,position_y=0.,
                      longitudinal_velocity=0.,lateral_velocity=0.)],
        "tracks":[sample(objects=objects)],
        "reference":[sample(points=tuple({"pose":pose(x)} for x in (-20.,0.,20.,50.,80.)))],
        "mode":[sample(mode=2,is_autoware_control_enabled=True,is_in_transition=False)],
        "gate":[sample(data=0)],"gear":[sample(report=2)],
    })


class FusionTests(TestCase):
    def test_basic_selection_and_unknown_map_fields(self):
        w=scene([actor(),actor("far",60),actor("side",10,12)])
        r=fuse_snapshot(w)
        self.assertEqual(len(r.all_objects),3)
        self.assertEqual([o["track_id"] for o in r.llm_input["objects"]],["track-a"])
        self.assertTrue(r.llm_input["objects"][0]["blocks_ego_corridor"])
        self.assertEqual(r.llm_input["ego"],{"speed_mps":0.,"gear":"DRIVE"})
        self.assertTrue(all(v is None for v in r.llm_input["route"].values()))
        self.assertTrue(all(v is None for v in r.llm_input["left_lane"].values()))
        self.assertEqual(r.llm_input["objects"][0]["activity_cues_status"],"not_evaluated")

    def test_stale_latest_does_not_resurrect_old_evidence(self):
        w=scene()
        w.samples["tracks"] += [sample(t=9.95,source=7,objects=[actor()])]
        r=fuse_snapshot(w)
        self.assertEqual(r.all_objects,[])
        self.assertFalse(r.llm_input["data_quality"]["topics"]["tracks"]["usable"])

    def test_half_open_end_and_future_header(self):
        w=scene()
        w.samples["tracks"] += [sample(t=10.,objects=[actor("future")])]
        self.assertEqual(fuse_snapshot(w).all_objects[0]["track_id"],"track-a")
        w.samples["tracks"]=[sample(t=9.9,source=10.1,objects=[actor()])]
        self.assertEqual(fuse_snapshot(w).all_objects,[])

    def test_missing_ego_keeps_all_tracks_but_abstains_on_geometry(self):
        w=scene()
        del w.samples["ego"]
        r=fuse_snapshot(w)
        self.assertEqual(len(r.all_objects),1)
        self.assertIsNone(r.all_objects[0]["distance_m"])
        self.assertIsNone(r.all_objects[0]["blocks_ego_corridor"])
        self.assertEqual(r.llm_input["objects"],[])

    def test_frame_mismatch_never_compares_coordinates(self):
        w=scene()
        w.samples["tracks"]=[sample(frame="base_link",objects=[actor()])]
        r=fuse_snapshot(w)
        self.assertIsNone(r.all_objects[0]["distance_m"])
        self.assertIsNone(r.all_objects[0]["blocks_ego_corridor"])
        self.assertFalse(r.llm_input["data_quality"]["ego_track_geometry_compatible"])

    def test_empty_reference_uses_explicit_proximity_fallback(self):
        w=scene()
        w.samples["reference"]=[sample(points=())]
        r=fuse_snapshot(w)
        o=r.llm_input["objects"][0]
        self.assertIsNone(o["blocks_ego_corridor"])
        self.assertEqual(o["relevance_reasons"],["nearby_actor_without_reference"])
        r=fuse_snapshot(w,FusionConfig(retain_nearby_without_reference=False))
        self.assertEqual(r.llm_input["objects"],[])

    def test_stale_reference_is_not_reused(self):
        w=scene()
        w.samples["reference"]=[sample(t=8,points=({"pose":pose(0)},{"pose":pose(30)}))]
        self.assertFalse(fuse_snapshot(w).llm_input["data_quality"]["reference_path_usable"])

    def test_marker_id_is_not_treated_as_tracking_id(self):
        w=scene()
        w.samples["cruise"]=[sample(markers=[marker(mid="12345")])]
        r=fuse_snapshot(w)
        self.assertEqual(r.associations[0]["track_id"],"track-a")
        self.assertEqual(r.associations[0]["marker_id"],"12345")
        self.assertEqual(r.llm_input["ego_waiting"]["blocking_objekt"],"O1")

    def test_ambiguous_marker_match_is_rejected(self):
        w=scene([actor("a",10),actor("b",10.5)])
        w.samples["cruise"]=[sample(markers=[marker(x=10.2)])]
        r=fuse_snapshot(w)
        self.assertEqual(r.associations[0]["status"],"ambiguous")
        self.assertIsNone(r.llm_input["ego_waiting"]["blocking_objekt"])

    def test_marker_radius_and_frame_gates(self):
        for m,status in ((marker(x=30),"too_far"),(marker(frame="odom"),"frame_mismatch")):
            w=scene()
            w.samples["cruise"]=[sample(markers=[m])]
            self.assertEqual(fuse_snapshot(w).associations[0]["status"],status)

    def test_marker_duplicate_assignment_is_rejected(self):
        w=scene()
        w.samples["cruise"]=[sample(markers=[marker(mid="1"),marker(mid="2")])]
        self.assertEqual({r["status"] for r in fuse_snapshot(w).associations},{"duplicate_assignment"})

    def test_marker_delete_and_deleteall(self):
        for deletion in (marker(action=2),marker(action=3)):
            w=scene()
            w.samples["cruise"]=[sample(markers=[marker(),deletion])]
            self.assertEqual(fuse_snapshot(w).associations,[])

    def test_expired_and_future_markers_are_rejected(self):
        for m in (marker(stamp=9),marker(stamp=10.1),marker(lifetime=10_000_000)):
            w=scene()
            w.samples["cruise"]=[sample(markers=[m])]
            self.assertEqual(fuse_snapshot(w).associations,[])

    def test_empty_marker_batch_does_not_reuse_previous_batch(self):
        w=scene()
        w.samples["cruise"]=[sample(t=9.8,markers=[marker(stamp=9.8)]),
                             sample(t=9.9,markers=[])]
        self.assertEqual(fuse_snapshot(w).associations,[])

    def test_remote_mode_does_not_claim_autonomous_blocker(self):
        w=scene()
        w.samples["mode"]=[sample(mode=4,is_autoware_control_enabled=True,is_in_transition=False)]
        w.samples["cruise"]=[sample(markers=[marker()])]
        r=fuse_snapshot(w).llm_input
        self.assertFalse(r["control"]["autonomous_command_path_selected"])
        self.assertIsNone(r["ego_waiting"]["blocking_objekt"])
        self.assertEqual(r["ego_waiting"]["candidate_blocking_objects"],["O1"])

    def test_status_change_stamp_can_be_old_if_periodic_report_fresh(self):
        w=scene()
        w.samples["mode"]=[sample(source=1,mode=2,is_autoware_control_enabled=True,is_in_transition=False)]
        self.assertTrue(fuse_snapshot(w).llm_input["control"]["autonomous_command_path_selected"])
        w.samples["mode"]=[sample(t=8,source=1,mode=2)]
        self.assertIsNone(fuse_snapshot(w).llm_input["control"]["autonomous_command_path_selected"])

    def test_green_signal_without_lane_assignment_does_not_mean_go(self):
        w=scene()
        w.samples["signals"]=[sample(signals=[{"traffic_light_group_id":"42",
            "elements":[{"color":3,"shape":1,"status":2,"confidence":.99}]}])]
        s=fuse_snapshot(w).llm_input["traffic_signal"]
        self.assertIsNone(s["state"])
        self.assertEqual(s["observed_signals"][0]["elements"][0]["color"],"green")

    def test_observed_history_is_bounded_and_left_censored(self):
        w=scene()
        w.samples["tracks"]=[sample(t=t,objects=[actor()]) for t in (9.5,9.7,9.9)]
        o=fuse_snapshot(w).all_objects[0]
        self.assertAlmostEqual(o["stationary_for_s"],.4)
        self.assertTrue(o["stationary_duration_is_lower_bound"])

    def test_history_movement_transition(self):
        w=scene()
        w.samples["tracks"]=[sample(t=9.5,objects=[actor(speed=2,stationary=False)]),
                             sample(t=9.7,objects=[actor()]),sample(objects=[actor()])]
        o=fuse_snapshot(w).all_objects[0]
        self.assertAlmostEqual(o["stationary_for_s"],.2)
        self.assertFalse(o["stationary_duration_is_lower_bound"])

    def test_stationary_disagreement_is_unknown(self):
        w=scene([actor(speed=0.,stationary=False)])
        o=fuse_snapshot(w).all_objects[0]
        self.assertIsNone(o["stationary_for_s"])
        self.assertTrue(o["stationary_evidence_disagreement"])
        self.assertEqual(o["low_speed_observed_s"],0.)

    def test_track_reappearance_is_not_a_proven_perception_dropout(self):
        w=scene()
        w.samples["tracks"]=[sample(t=9.5,objects=[actor()]),sample(t=9.7,objects=[]),
                             sample(objects=[actor()])]
        o=fuse_snapshot(w).all_objects[0]
        self.assertEqual(o["observed_track_gap_count"],1)
        self.assertEqual(o["stationary_for_s"],0.)
        self.assertTrue(o["stationary_duration_is_lower_bound"])

    def test_stream_gap_does_not_count_as_single_track_dropout(self):
        w=scene()
        w.samples["tracks"]=[sample(t=8,objects=[actor()]),sample(t=9.7,objects=[]),
                             sample(objects=[actor()])]
        self.assertEqual(fuse_snapshot(w).all_objects[0]["observed_track_gap_count"],0)

    def test_nonfinite_measurements_serialize_to_null(self):
        w=scene([actor(speed=float("nan"))])
        r=fuse_snapshot(w)
        self.assertIsNone(r.all_objects[0]["speed_mps"])
        json.dumps(r.llm_input,allow_nan=False)
        self.assertEqual(json_safe({"a":np.array([1.,float("inf")])}),{"a":[1.,None]})

    def test_cap_is_explicit_and_preserves_all_objects(self):
        w=scene([actor("a",10),actor("b",20)])
        r=fuse_snapshot(w,FusionConfig(max_objects=1))
        self.assertEqual(len(r.all_objects),2)
        self.assertEqual(len(r.llm_input["objects"]),1)
        self.assertEqual(r.llm_input["data_quality"]["omitted_relevant_objects"],1)

    def test_duplicate_tracking_ids_fail_loudly(self):
        with self.assertRaises(ValueError):
            fuse_snapshot(scene([actor(),actor()]))

    def test_cap_does_not_turn_two_blockers_into_a_unique_blocker(self):
        w=scene([actor("a",10),actor("b",20)])
        w.samples["cruise"]=[sample(markers=[marker(x=10,mid="1"),marker(x=20,mid="2")])]
        r=fuse_snapshot(w,FusionConfig(max_objects=1))
        self.assertIsNone(r.llm_input["ego_waiting"]["blocking_objekt"])
        self.assertEqual(r.llm_input["ego_waiting"]["candidate_blocking_objects"],["O1","O2"])

    def test_invalid_config_and_window(self):
        for options in ({"max_age_s":0},{"lookahead_m":float("nan")},
                        {"match_radius_m":-1},{"max_objects":True},
                        {"ambiguity_margin_m":-1},{"retain_nearby_without_reference":"yes"}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                FusionConfig(**options)
        with self.assertRaises(ValueError):
            SnapshotWindow(10,5,0)
        with self.assertRaises(ValueError):
            SnapshotWindow(0,10*NS,0,{"ego":[sample(9),sample(8)]})


class GeometryTests(TestCase):
    def test_rotated_bbox_overlap(self):
        a=actor(y=3.)
        a["pose"]=pose(10.,3.,math.pi/2)
        path=np.array([[0.,0.],[20.,0.]])
        self.assertTrue(corridor_overlap(footprint(a),path,1.5))
        a["pose"]=pose(10.,5.,math.pi/2)
        self.assertFalse(corridor_overlap(footprint(a),path,1.5))

    def test_clipping_excludes_far_behind_and_far_ahead(self):
        path=clip_path(np.array([[-50.,0.],[50.,0.]]),50.,90.)
        np.testing.assert_array_equal(path,np.array([[0.,0.],[40.,0.]]))
        for x in (-10,50):
            self.assertFalse(corridor_overlap(footprint(actor(x=x)),path,1.5))

    def test_unknown_orientation_abstains_but_keeps_conservative_candidate(self):
        a=actor()
        a["orientation_availability"]=0
        o=fuse_snapshot(scene([a])).all_objects[0]
        self.assertIsNone(o["blocks_ego_corridor"])
        self.assertTrue(o["reference_corridor_candidate"])

    def test_unknown_polygon_heading_is_not_guessed(self):
        a=actor()
        a["orientation_availability"]=1
        a["shape"].update(type=2,footprint=[{"x":0,"y":0},{"x":1,"y":0},{"x":0,"y":1}])
        self.assertIsNone(footprint(a))

    def test_invalid_path_not_bridged_and_duplicates_removed(self):
        self.assertIsNone(path_xy([{"pose":pose()},{"pose":pose(float("nan"))},{"pose":pose(2)}]))
        self.assertIsNone(path_xy([{"pose":pose()},{"pose":pose()}]))
        self.assertEqual(len(path_xy([{"pose":pose()},{"pose":pose()},{"pose":pose(2)}])),2)

    def test_cylinder_needs_no_yaw_and_inside_large_object(self):
        a=actor()
        a.update(orientation_availability=0)
        a["shape"]["type"]=1
        self.assertEqual(footprint(a).shape,(32,2))
        polygon=np.array([[-10.,-10.],[10.,-10.],[10.,10.],[-10.,10.]])
        self.assertTrue(corridor_overlap(polygon,np.array([[0.,0.],[1.,0.]]),.1))


HEADER_SCHEMA = """
================================================================================
MSG: std_msgs/Header
builtin_interfaces/Time stamp
string frame_id
================================================================================
MSG: builtin_interfaces/Time
int32 sec
uint32 nanosec
"""
CAMERA_SCHEMA = "std_msgs/Header header\nstring format\nuint8[] data\n" + HEADER_SCHEMA
GEAR_SCHEMA = "builtin_interfaces/Time stamp\nuint8 report\n" + HEADER_SCHEMA


def stamp(t):
    ns=round(t*NS)
    return {"sec":ns//NS,"nanosec":ns%NS}


def camera_message(t,color):
    buf=BytesIO()
    Image.new("RGB",(12,8),color).save(buf,"PNG")
    return {"header":{"stamp":stamp(t),"frame_id":"camera"},
            "format":"png","data":buf.getvalue()}


class SnapshotIOTests(TestCase):
    def setUp(self):
        directory=TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root=Path(directory.name)
        self.first=self.root/"one.mcap"
        self.second=self.root/"two.mcap"
        self.write_bag(self.first,[(1,(0,0,0)),(5,(255,0,0)),(7,(0,255,0))])
        self.write_bag(self.second,[(9.9,(0,0,255)),(10,(255,255,255))])
        self.paths=(self.first,self.second)

    @staticmethod
    def write_bag(path,entries):
        with path.open("wb") as stream, Writer(stream) as writer:
            camera=writer.register_msgdef("sensor_msgs/msg/CompressedImage",CAMERA_SCHEMA)
            gear=writer.register_msgdef("autoware_vehicle_msgs/msg/GearReport",GEAR_SCHEMA)
            for t,color in entries:
                writer.write_message(TOPICS["camera"],camera,camera_message(t,color),log_time=round(t*NS))
                writer.write_message(TOPICS["gear"],gear,{"stamp":stamp(t),"report":2},log_time=round(t*NS))

    def test_real_mcap_half_open_multifile_and_last_rgb_only(self):
        cls=EXTRACTORS[TOPICS["camera"]]
        with patch.object(cls,"_decode_rgb",wraps=cls._decode_rgb) as decode:
            w=load_snapshot(tuple(reversed(self.paths)),end_time=10*NS)
        self.assertEqual(decode.call_count,1)
        self.assertEqual([s.arrival_ns for s in w.samples["gear"]],[5*NS,7*NS,9_900_000_000])
        np.testing.assert_array_equal(w.camera_rgb[0,0],[0,0,255])
        self.assertEqual(w.camera_rgb.dtype,np.uint8)
        self.assertEqual(w.camera_info["source_ns"],9_900_000_000)
        self.assertIn(TOPICS["tracks"],w.missing_topics)

    def test_relative_origin_uses_earliest_file_not_argument_order(self):
        self.assertEqual(resolve_window(tuple(reversed(self.paths)),snapshot_s=9),(5*NS,10*NS,5*NS))
        self.assertEqual(bag_inventory(self.paths)[1:],(NS,10*NS))

    def test_extra_history_does_not_change_snapshot_window(self):
        w=load_snapshot(self.paths,end_time=10*NS,history_s=4)
        self.assertEqual(w.start_ns,5*NS)
        self.assertEqual(w.history_start_ns,NS)
        self.assertEqual(w.samples["gear"][0].arrival_ns,NS)
        self.assertEqual(w.rejected_samples["camera"],1)
        self.assertEqual(w.camera_info["source_ns"],9_900_000_000)

    def test_no_camera_in_main_window_does_not_reuse_prehistory(self):
        w=load_snapshot(self.first,end_time=10*NS,duration_s=2,history_s=7)
        self.assertIsNone(w.camera_rgb)
        self.assertEqual(w.camera_info["status"],"missing")

    def test_disable_camera_never_decodes(self):
        cls=EXTRACTORS[TOPICS["camera"]]
        with patch.object(cls,"_decode_rgb",side_effect=AssertionError("decode")):
            w=load_snapshot(self.paths,end_time=10*NS,include_camera=False)
        self.assertEqual(w.camera_info["status"],"disabled")

    def test_future_camera_header_is_not_exported(self):
        path=self.root/"future.mcap"
        with path.open("wb") as stream, Writer(stream) as writer:
            schema=writer.register_msgdef("sensor_msgs/msg/CompressedImage",CAMERA_SCHEMA)
            writer.write_message(TOPICS["camera"],schema,camera_message(10.1,(255,0,0)),
                                 log_time=9_900_000_000)
        cls=EXTRACTORS[TOPICS["camera"]]
        with patch.object(cls,"_decode_rgb",side_effect=AssertionError("decode")):
            w=load_snapshot(path,end_time=10*NS)
        self.assertIsNone(w.camera_rgb)
        self.assertEqual(w.rejected_samples["camera"],1)

    def test_sensor_stamped_prehistory_is_not_used_as_current_image(self):
        path=self.root/"delayed.mcap"
        with path.open("wb") as stream, Writer(stream) as writer:
            schema=writer.register_msgdef("sensor_msgs/msg/CompressedImage",CAMERA_SCHEMA)
            writer.write_message(TOPICS["camera"],schema,camera_message(4.,(255,0,0)),
                                 log_time=9_900_000_000)
        w=load_snapshot(path,end_time=10*NS)
        self.assertIsNone(w.camera_rgb)
        self.assertEqual(w.rejected_samples["camera"],1)

    def test_empty_window_preserves_unknowns(self):
        w=load_snapshot(self.paths,end_time=20*NS)
        r=fuse_snapshot(w)
        self.assertEqual(r.all_objects,[])
        self.assertIsNone(r.llm_input["ego"]["speed_mps"])
        self.assertIsNone(w.camera_rgb)

    def test_time_and_path_validation(self):
        for kwargs in ({},{"end_time":10*NS,"snapshot_s":1},
                       {"end_time":True},{"end_time":10*NS,"duration_s":-1},
                       {"end_time":10*NS,"history_s":float("inf")}):
            with self.subTest(kwargs=kwargs),self.assertRaises((ValueError,TypeError)):
                resolve_window(self.paths,**kwargs)
        with self.assertRaises(ValueError):
            normalize_paths([self.first,self.first])
        with self.assertRaises(ValueError):
            normalize_paths([])

    def test_export_rgb_and_strict_json_and_no_overwrite(self):
        run=extract_llm_snapshot(self.paths,end_time=10*NS,output_dir=self.root/"out")
        self.assertEqual(set(run.paths),{"front_camera","all_objects","llm_input","fusion_debug"})
        with Image.open(run.paths["front_camera"]) as im:
            self.assertEqual(im.mode,"RGB")
            self.assertEqual(im.getpixel((0,0)),(0,0,255))
        data=json.loads(run.paths["llm_input"].read_text())
        self.assertEqual(data,run.fusion.llm_input)
        self.assertEqual(data["front_camera"]["path"],"front_camera.png")
        self.assertEqual(json.loads(run.paths["all_objects"].read_text())["all_objects"],[])
        before=run.paths["llm_input"].read_bytes()
        with self.assertRaises(FileExistsError):
            export_snapshot(run.window,run.fusion,self.root/"out")
        self.assertEqual(run.paths["llm_input"].read_bytes(),before)

    def test_existing_output_rejected_before_reading(self):
        out=self.root/"exists"
        out.mkdir()
        with patch("data_pipeline.snapshot_fusion.load_snapshot",side_effect=AssertionError("read")):
            with self.assertRaises(FileExistsError):
                extract_llm_snapshot(self.paths,end_time=10*NS,output_dir=out)

    def test_stale_camera_remains_visible_but_marked_stale(self):
        w=load_snapshot(self.first,end_time=8*NS)
        paths=export_snapshot(w,fuse_snapshot(w),self.root/"stale")
        self.assertEqual(json.loads(paths["llm_input"].read_text())["front_camera"]["status"],"stale")


if __name__ == "__main__":
    main()
