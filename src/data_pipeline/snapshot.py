from data_pipeline.timeframe import TimeFrame
from data_pipeline.feature_extraction import EXTRACTORS, build_extractors


class SnapshotData:

    def __init__(self):

        self.OBJECT_DETECTION_TOPICS = {
            "ego": "/localization/kinematic_state",
            "tracks": "/perception/object_recognition/tracking/objects",
            "mode": "/control/vehicle_cmd_gate/operation_mode",
            "gate": "/control/current_gate_mode",
            "reference": "/planning/path_reference/static_obstacle_avoidance",
            "cruise": "/planning/scenario_planning/lane_driving/motion_planning/obstacle_cruise_planner/debug/marker",
            "avoidance": "/planning/scenario_planning/lane_driving/behavior_planning/behavior_path_planner/info/static_obstacle_avoidance",
        }

        self.SNAPSHOT_S = 27.2  # Sekunden ab Beginn des Bags; später gezielt verändern
        self.MAX_AGE_S = 0.3  # Demo: maximal erlaubtes Alter beim Rückwärts-Abgleich
        self.MATCH_RADIUS_M = 2.0  # Demo: räumliches Zuordnungstor
        self.AMBIGUITY_MARGIN_M = 0.75
        self.CORRIDOR_HALF_WIDTH_M = (
            1.5  # Demo inkl. Puffer; mit EDGAR-Geometrie kalibrieren!
        )
        self.STATIONARY_SPEED_MPS = 0.3
        self.LOOKAHEAD_M = 40.0

        self.CAMERA_TOPICS = {
            "front_camera": "/edgar/sensor/camera/basler/frontcenter/image_resized_compressed",
            "front_left_camera": "/edgar/sensor/camera/basler/frontleft/image_resized_compressed",
            "front_right_camera": "/edgar/sensor/camera/basler/frontright/image_resized_compressed",
        }

    def get(self, timeframe: TimeFrame):

        extractors = build_extractors(
            (self.OBJECT_DETECTION_TOPICS | self.CAMERA_TOPICS).values()
        )

        base


def main():

    snapshot_data = SnapshotData()

    timeframe = TimeFrame(
        start_ns="2026-06-17 08:04:36.623580789+00:00",
        end_ns="2026-06-17 08:04:41.623580789+00:00",
    )

    data = snapshot_data.get(timeframe=timeframe)


if __name__ == "__main__":
    main()
