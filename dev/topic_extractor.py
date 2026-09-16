from data_pipeline.ros import ROS2
from data_pipeline.timeframe import TimeFrame
from data_pipeline.feature_extraction import EXTRACTORS
from contextlib import ExitStack
from pathlib import Path

LLM_TOPICS = [
    # Egozustand
    "/localization/kinematic_state",
    "/localization/acceleration",
    "/vehicle/status/velocity_status",
    "/vehicle/status/steering_status",
    # Objekte
    "/perception/object_recognition/tracking/objects",
    # Planung
    "/planning/scenario_planning/trajectory",
    "/planning/path_reference/static_obstacle_avoidance",
    "/planning/path_candidate/static_obstacle_avoidance",
    "/planning/velocity_factors/static_obstacle_avoidance",
    # Ausführung
    "/control/command/control_cmd",
    # Systemzustand
    "/vehicle/status/control_mode",
    "/system/operation_mode/state",
    "/system/fail_safe/mrm_state",
    "/diagnostics",
    # Für Koordinatentransformationen
    "/tf",
    "/tf_static",
]


CAMERA_TOPICS = [
    "/edgar/sensor/camera/basler/frontcenter/image_resized_compressed",
    "/edgar/sensor/camera/basler/frontleft/image_resized_compressed",
    "/edgar/sensor/camera/basler/frontright/image_resized_compressed",
]

# define paths
PATH = Path(
    "/Users/jonaskobel/Documents/Semesterarbeit/scen2/scen2.1/rosbag2_2026_06_17-09_43_01_6_cut.mcap"
)
# Enable only when a debug video is needed; RGB extraction is the fast default.
DEBUG_VIDEO = True


ros2 = ROS2()

timeframe = TimeFrame(
    start_ns="2026-06-17 07:47:37.250000279+00:00",
    end_ns="2026-06-17 07:47:42.250000279+00:00",
)


# EXTRACTORS selects the matching concrete class for each camera topic.
# Alternatives: cls() for metadata only, cls(last_n_picture=5) for RGB pictures.
# A single bag pass processes the complete selected window for all cameras.
# Recording times are supplied automatically; repeated camera stamps are safe.
with ExitStack() as stack:
    processors = {
        topic: stack.enter_context(
            EXTRACTORS[topic](last_n_picture=5, video=DEBUG_VIDEO)
        )
        for topic in CAMERA_TOPICS
    }
    results = ros2.ros_bag_extract(
        PATH,
        extractors={
            topic: (topic, processor) for topic, processor in processors.items()
        },
        start_ns=timeframe.start,
        end_ns=timeframe.end,
    )

for topic, processor in processors.items():
    print(f"\n{topic}")
    for key, value in processor.get_values().items():
        # Printing full RGB arrays is unnecessary and slow.
        if key == "pictures":
            print(f"{key}: {[picture.shape for picture in value]}")
        else:
            print(f"{key}: {value}")
