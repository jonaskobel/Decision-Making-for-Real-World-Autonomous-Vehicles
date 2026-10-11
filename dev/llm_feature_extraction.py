from pathlib import Path
from data_pipeline.ros import ROS2
from data_pipeline.timeframe import TimeFrame
from data_pipeline.feature_extraction import EXTRACTORS, build_extractors
from data_pipeline.scene_loader import load_scene
from utils.ros_message_helpers import ns_to_timestamp, timestamp_to_ns


def main():

    DUMP_PATH = Path(
        "/Users/jonaskobel/Library/Mobile Documents/com~apple~CloudDocs/TUM /Semesterarbeit/Decision-Making-for-Real-World-Autonomous-Vehicles/dump"
    )

    timeframe = TimeFrame(
        start_ns="2026-06-17 08:04:36.623580789+00:00",
        end_ns="2026-06-17 08:04:41.623580789+00:00",
    )
    # scene 2 starts at: '2026-06-17 08:04:31.623580789+00:00'

    scene = load_scene("scene2")

    LLM_FEATURES = ["/perception/object_recognition/tracking/objects"]

    llm_topic_extractor = build_extractors(LLM_FEATURES)

    results = ROS2().ros_bag_extract(
        path=scene.paths,
        extractors=llm_topic_extractor,
        start_ns=timeframe.start,
        end_ns=timeframe.end,
    )

    print(".")


if __name__ == "__main__":
    main()
