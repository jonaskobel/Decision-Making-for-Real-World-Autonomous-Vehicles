"""One concrete extractor class for each of the 155 recorded EDGAR topics."""

from collections.abc import Iterable
from importlib import import_module
from types import MappingProxyType

from .ego import Ego, EgoFeatures
from .failure_mode import FailureModeDetection, FailureModeFeatures
from .extractor import FeatureExtractor, TopicFeatureExtractor, TopicFeatures

_TOPIC_CLASSES = {
    "/api/autoware/get/emergency": ("api_get_emergency", "ApiGetEmergency"),
    "/api/autoware/get/engage": ("api_get_engage", "ApiGetEngage"),
    "/api/external/get/rtc_status": ("api_get_rtc_status", "ApiGetRtcStatus"),
    "/api/operation_mode/state": ("api_operation_mode_state", "ApiOperationModeState"),
    "/api/planning/velocity_factors": (
        "api_planning_velocity_factors",
        "ApiPlanningVelocityFactors",
    ),
    "/autoware_orientation": ("autoware_orientation", "AutowareOrientation"),
    "/control/autonomous_emergency_braking/virtual_wall": (
        "control_autonomous_emergency_braking_virtual_wall",
        "ControlAutonomousEmergencyBrakingVirtualWall",
    ),
    "/control/command/control_cmd": (
        "control_command_control_cmd",
        "ControlCommandControlCmd",
    ),
    "/control/command/emergency_cmd": (
        "control_command_emergency_cmd",
        "ControlCommandEmergencyCmd",
    ),
    "/control/command/gear_cmd": ("control_command_gear_cmd", "ControlCommandGearCmd"),
    "/control/command/hazard_lights_cmd": (
        "control_command_hazard_lights_cmd",
        "ControlCommandHazardLightsCmd",
    ),
    "/control/command/turn_indicators_cmd": (
        "control_command_turn_indicators_cmd",
        "ControlCommandTurnIndicatorsCmd",
    ),
    "/control/control_validator/virtual_wall": (
        "control_control_validator_virtual_wall",
        "ControlControlValidatorVirtualWall",
    ),
    "/control/current_gate_mode": (
        "control_current_gate_mode",
        "ControlCurrentGateMode",
    ),
    "/control/shift_decider/gear_cmd": (
        "control_shift_decider_gear_cmd",
        "ControlShiftDeciderGearCmd",
    ),
    "/control/trajectory_follower/control_cmd": (
        "control_trajectory_follower_control_cmd",
        "ControlTrajectoryFollowerControlCmd",
    ),
    "/control/trajectory_follower/lateral/diagnostic": (
        "control_lateral_diagnostic",
        "ControlLateralDiagnostic",
    ),
    "/control/trajectory_follower/lateral/predicted_trajectory": (
        "control_lateral_predicted_trajectory",
        "ControlLateralPredictedTrajectory",
    ),
    "/control/trajectory_follower/longitudinal/diagnostic": (
        "control_longitudinal_diagnostic",
        "ControlLongitudinalDiagnostic",
    ),
    "/control/trajectory_follower/longitudinal/slope_angle": (
        "control_longitudinal_slope_angle",
        "ControlLongitudinalSlopeAngle",
    ),
    "/control/trajectory_follower/longitudinal/stop_reason": (
        "control_longitudinal_stop_reason",
        "ControlLongitudinalStopReason",
    ),
    "/control/vehicle_cmd_gate/operation_mode": (
        "control_vehicle_cmd_gate_operation_mode",
        "ControlVehicleCmdGateOperationMode",
    ),
    "/diagnostics": ("diagnostics", "Diagnostics"),
    "/diagnostics/actuators": ("diagnostics_actuators", "DiagnosticsActuators"),
    "/edgar/can/gateway_states": ("edgar_can_gateway_states", "EdgarCanGatewayStates"),
    "/edgar/can/gps_vw": ("edgar_can_gps_vw", "EdgarCanGpsVw"),
    "/edgar/can/heading_vw": ("edgar_can_heading_vw", "EdgarCanHeadingVw"),
    "/edgar/can/lane_change_assist_left_state": (
        "edgar_can_lane_change_assist_left_state",
        "EdgarCanLaneChangeAssistLeftState",
    ),
    "/edgar/can/lane_change_assist_right_state": (
        "edgar_can_lane_change_assist_right_state",
        "EdgarCanLaneChangeAssistRightState",
    ),
    "/edgar/can/motion_vw": ("edgar_can_motion_vw", "EdgarCanMotionVw"),
    "/edgar/can/powertrain1": ("edgar_can_powertrain1", "EdgarCanPowertrain1"),
    "/edgar/can/steering_vw": ("edgar_can_steering_vw", "EdgarCanSteeringVw"),
    "/edgar/can/traffic_signs": ("edgar_can_traffic_signs", "EdgarCanTrafficSigns"),
    "/edgar/can/wheelspeed_vw": ("edgar_can_wheelspeed_vw", "EdgarCanWheelspeedVw"),
    "/edgar/hardware/diagnostics": (
        "edgar_hardware_diagnostics",
        "EdgarHardwareDiagnostics",
    ),
    "/edgar/perception/can_objects": (
        "edgar_perception_can_objects",
        "EdgarPerceptionCanObjects",
    ),
    "/edgar/perception/can_objects/debug": (
        "edgar_can_objects_debug",
        "EdgarCanObjectsDebug",
    ),
    "/edgar/sensor/camera/basler/frontcenter/camera_info": (
        "edgar_frontcenter_camera_info",
        "EdgarFrontcenterCameraInfo",
    ),
    "/edgar/sensor/camera/basler/frontcenter/camera_info_long": (
        "edgar_frontcenter_camera_info_long",
        "EdgarFrontcenterCameraInfoLong",
    ),
    "/edgar/sensor/camera/basler/frontcenter/image_resized_compressed": (
        "edgar_frontcenter_image_resized_compressed",
        "EdgarFrontcenterImageResizedCompressed",
    ),
    "/edgar/sensor/camera/basler/frontcenter/image_resized_long_compressed": (
        "edgar_frontcenter_image_resized_long_compressed",
        "EdgarFrontcenterImageResizedLongCompressed",
    ),
    "/edgar/sensor/camera/basler/frontcenterreal/camera_info": (
        "edgar_frontcenterreal_camera_info",
        "EdgarFrontcenterrealCameraInfo",
    ),
    "/edgar/sensor/camera/basler/frontcenterreal/image_resized_compressed": (
        "edgar_frontcenterreal_image_resized_compressed",
        "EdgarFrontcenterrealImageResizedCompressed",
    ),
    "/edgar/sensor/camera/basler/frontleft/camera_info": (
        "edgar_frontleft_camera_info",
        "EdgarFrontleftCameraInfo",
    ),
    "/edgar/sensor/camera/basler/frontleft/image_resized_compressed": (
        "edgar_frontleft_image_resized_compressed",
        "EdgarFrontleftImageResizedCompressed",
    ),
    "/edgar/sensor/camera/basler/frontright/camera_info": (
        "edgar_frontright_camera_info",
        "EdgarFrontrightCameraInfo",
    ),
    "/edgar/sensor/camera/basler/frontright/image_resized_compressed": (
        "edgar_frontright_image_resized_compressed",
        "EdgarFrontrightImageResizedCompressed",
    ),
    "/edgar/sensor/camera/basler/rearcenter/camera_info": (
        "edgar_rearcenter_camera_info",
        "EdgarRearcenterCameraInfo",
    ),
    "/edgar/sensor/camera/basler/rearcenter/image_resized_compressed": (
        "edgar_rearcenter_image_resized_compressed",
        "EdgarRearcenterImageResizedCompressed",
    ),
    "/edgar/sensor/camera/basler/rearleft/camera_info": (
        "edgar_rearleft_camera_info",
        "EdgarRearleftCameraInfo",
    ),
    "/edgar/sensor/camera/basler/rearleft/image_resized_compressed": (
        "edgar_rearleft_image_resized_compressed",
        "EdgarRearleftImageResizedCompressed",
    ),
    "/edgar/sensor/camera/basler/rearright/camera_info": (
        "edgar_rearright_camera_info",
        "EdgarRearrightCameraInfo",
    ),
    "/edgar/sensor/camera/basler/rearright/image_resized_compressed": (
        "edgar_rearright_image_resized_compressed",
        "EdgarRearrightImageResizedCompressed",
    ),
    "/edgar/sensor/gnss/novatel/center/bestgnsspos": (
        "edgar_center_bestgnsspos",
        "EdgarCenterBestgnsspos",
    ),
    "/edgar/sensor/gnss/novatel/center/bestpos": (
        "edgar_center_bestpos",
        "EdgarCenterBestpos",
    ),
    "/edgar/sensor/gnss/novatel/center/bestvel": (
        "edgar_center_bestvel",
        "EdgarCenterBestvel",
    ),
    "/edgar/sensor/gnss/novatel/center/imu": ("edgar_center_imu", "EdgarCenterImu"),
    "/edgar/sensor/gnss/novatel/center/inspva": (
        "edgar_center_inspva",
        "EdgarCenterInspva",
    ),
    "/edgar/sensor/gnss/novatel/center/insstdev": (
        "edgar_center_insstdev",
        "EdgarCenterInsstdev",
    ),
    "/edgar/sensor/gnss/novatel/center/rawimu": (
        "edgar_center_rawimu",
        "EdgarCenterRawimu",
    ),
    "/edgar/statusmonitor/diagnostics": (
        "edgar_statusmonitor_diagnostics",
        "EdgarStatusmonitorDiagnostics",
    ),
    "/localization/acceleration": (
        "localization_acceleration",
        "LocalizationAcceleration",
    ),
    "/localization/kinematic_state": ("ego", "Ego"),
    "/localization/pose_estimator/exe_time_ms": (
        "localization_pose_estimator_exe_time_ms",
        "LocalizationPoseEstimatorExeTimeMs",
    ),
    "/localization/pose_estimator/initial_pose_with_covariance": (
        "localization_pose_estimator_initial_pose_with_covariance",
        "LocalizationPoseEstimatorInitialPoseWithCovariance",
    ),
    "/localization/pose_estimator/initial_to_result_distance": (
        "localization_pose_estimator_initial_to_result_distance",
        "LocalizationPoseEstimatorInitialToResultDistance",
    ),
    "/localization/pose_estimator/initial_to_result_distance_new": (
        "localization_pose_estimator_initial_to_result_distance_new",
        "LocalizationPoseEstimatorInitialToResultDistanceNew",
    ),
    "/localization/pose_estimator/initial_to_result_distance_old": (
        "localization_pose_estimator_initial_to_result_distance_old",
        "LocalizationPoseEstimatorInitialToResultDistanceOld",
    ),
    "/localization/pose_estimator/iteration_num": (
        "localization_pose_estimator_iteration_num",
        "LocalizationPoseEstimatorIterationNum",
    ),
    "/localization/pose_estimator/ndt_scan_matcher/pose_with_covariance": (
        "localization_ndt_scan_matcher_pose_with_covariance",
        "LocalizationNdtScanMatcherPoseWithCovariance",
    ),
    "/localization/pose_estimator/points_aligned": (
        "localization_pose_estimator_points_aligned",
        "LocalizationPoseEstimatorPointsAligned",
    ),
    "/localization/pose_estimator/pose_covariance_modifier_node/debug/gnss_position_stddev": (
        "localization_debug_gnss_position_stddev",
        "LocalizationDebugGnssPositionStddev",
    ),
    "/localization/pose_estimator/pose_covariance_modifier_node/selected_pose_type": (
        "localization_pose_covariance_modifier_node_selected_pose_type",
        "LocalizationPoseCovarianceModifierNodeSelectedPoseType",
    ),
    "/localization/pose_estimator/pose_with_covariance": (
        "localization_pose_estimator_pose_with_covariance",
        "LocalizationPoseEstimatorPoseWithCovariance",
    ),
    "/localization/pose_estimator/transform_probability": (
        "localization_pose_estimator_transform_probability",
        "LocalizationPoseEstimatorTransformProbability",
    ),
    "/localization/pose_twist_fusion_filter/kinematic_state": (
        "localization_pose_twist_fusion_filter_kinematic_state",
        "LocalizationPoseTwistFusionFilterKinematicState",
    ),
    "/localization/pose_twist_fusion_filter/pose": (
        "localization_pose_twist_fusion_filter_pose",
        "LocalizationPoseTwistFusionFilterPose",
    ),
    "/localization/pose_twist_fusion_filter/twist_with_covariance": (
        "localization_pose_twist_fusion_filter_twist_with_covariance",
        "LocalizationPoseTwistFusionFilterTwistWithCovariance",
    ),
    "/localization/pose_with_covariance": (
        "localization_pose_with_covariance",
        "LocalizationPoseWithCovariance",
    ),
    "/localization/twist_estimator/twist_with_covariance": (
        "localization_twist_estimator_twist_with_covariance",
        "LocalizationTwistEstimatorTwistWithCovariance",
    ),
    "/localization/twist_estimator/twist_with_covariance_raw": (
        "localization_twist_estimator_twist_with_covariance_raw",
        "LocalizationTwistEstimatorTwistWithCovarianceRaw",
    ),
    "/perception/object_recognition/detection/bevfusion/objects": (
        "perception_bevfusion_objects",
        "PerceptionBevfusionObjects",
    ),
    "/perception/object_recognition/detection/bevfusion/validation/objects": (
        "perception_validation_objects",
        "PerceptionValidationObjects",
    ),
    "/perception/object_recognition/detection/clustering/objects": (
        "perception_clustering_objects",
        "PerceptionClusteringObjects",
    ),
    "/perception/object_recognition/detection/objects": (
        "perception_detection_objects",
        "PerceptionDetectionObjects",
    ),
    "/perception/object_recognition/objects": (
        "perception_object_recognition_objects",
        "PerceptionObjectRecognitionObjects",
    ),
    "/perception/object_recognition/prediction/maneuver": (
        "perception_prediction_maneuver",
        "PerceptionPredictionManeuver",
    ),
    "/perception/object_recognition/prediction/objects": (
        "perception_prediction_objects",
        "PerceptionPredictionObjects",
    ),
    "/perception/object_recognition/tracking/objects": (
        "perception_tracking_objects",
        "PerceptionTrackingObjects",
    ),
    "/perception/obstacle_segmentation/pointcloud": (
        "perception_obstacle_segmentation_pointcloud",
        "PerceptionObstacleSegmentationPointcloud",
    ),
    "/perception/occupancy_grid_map/map": (
        "perception_occupancy_grid_map_map",
        "PerceptionOccupancyGridMapMap",
    ),
    "/perception/traffic_light_recognition/frontcenter/classification/traffic_signals": (
        "perception_classification_traffic_signals",
        "PerceptionClassificationTrafficSignals",
    ),
    "/perception/traffic_light_recognition/frontcenter_long/classification/traffic_signals": (
        "perception_frontcenter_long_classification_traffic_signals",
        "PerceptionFrontcenterLongClassificationTrafficSignals",
    ),
    "/perception/traffic_light_recognition/traffic_signals": (
        "perception_traffic_light_recognition_traffic_signals",
        "PerceptionTrafficLightRecognitionTrafficSignals",
    ),
    "/planning/auto_mode_status/static_obstacle_avoidance_left": (
        "planning_auto_mode_status_static_obstacle_avoidance_left",
        "PlanningAutoModeStatusStaticObstacleAvoidanceLeft",
    ),
    "/planning/auto_mode_status/static_obstacle_avoidance_right": (
        "planning_auto_mode_status_static_obstacle_avoidance_right",
        "PlanningAutoModeStatusStaticObstacleAvoidanceRight",
    ),
    "/planning/cooperate_status/static_obstacle_avoidance_left": (
        "planning_cooperate_status_static_obstacle_avoidance_left",
        "PlanningCooperateStatusStaticObstacleAvoidanceLeft",
    ),
    "/planning/cooperate_status/static_obstacle_avoidance_right": (
        "planning_cooperate_status_static_obstacle_avoidance_right",
        "PlanningCooperateStatusStaticObstacleAvoidanceRight",
    ),
    "/planning/debug/objects_of_interest/intersection": (
        "planning_objects_of_interest_intersection",
        "PlanningObjectsOfInterestIntersection",
    ),
    "/planning/debug/objects_of_interest/obstacle_cruise_planner": (
        "planning_objects_of_interest_obstacle_cruise_planner",
        "PlanningObjectsOfInterestObstacleCruisePlanner",
    ),
    "/planning/debug/objects_of_interest/static_obstacle_avoidance_left": (
        "planning_objects_of_interest_static_obstacle_avoidance_left",
        "PlanningObjectsOfInterestStaticObstacleAvoidanceLeft",
    ),
    "/planning/debug/objects_of_interest/static_obstacle_avoidance_right": (
        "planning_objects_of_interest_static_obstacle_avoidance_right",
        "PlanningObjectsOfInterestStaticObstacleAvoidanceRight",
    ),
    "/planning/path_candidate/lane_change_left": (
        "planning_path_candidate_lane_change_left",
        "PlanningPathCandidateLaneChangeLeft",
    ),
    "/planning/path_candidate/lane_change_right": (
        "planning_path_candidate_lane_change_right",
        "PlanningPathCandidateLaneChangeRight",
    ),
    "/planning/path_candidate/static_obstacle_avoidance": (
        "planning_path_candidate_static_obstacle_avoidance",
        "PlanningPathCandidateStaticObstacleAvoidance",
    ),
    "/planning/path_reference/static_obstacle_avoidance": (
        "planning_path_reference_static_obstacle_avoidance",
        "PlanningPathReferenceStaticObstacleAvoidance",
    ),
    "/planning/scenario_planning/current_max_velocity": (
        "planning_scenario_planning_current_max_velocity",
        "PlanningScenarioPlanningCurrentMaxVelocity",
    ),
    "/planning/scenario_planning/lane_driving/behavior_planning/behavior_path_planner/debug/static_obstacle_avoidance": (
        "planning_debug_static_obstacle_avoidance",
        "PlanningDebugStaticObstacleAvoidance",
    ),
    "/planning/scenario_planning/lane_driving/behavior_planning/behavior_path_planner/drivable_lanes/static_obstacle_avoidance": (
        "planning_drivable_lanes_static_obstacle_avoidance",
        "PlanningDrivableLanesStaticObstacleAvoidance",
    ),
    "/planning/scenario_planning/lane_driving/behavior_planning/behavior_path_planner/info/static_obstacle_avoidance": (
        "planning_info_static_obstacle_avoidance",
        "PlanningInfoStaticObstacleAvoidance",
    ),
    "/planning/scenario_planning/lane_driving/behavior_planning/behavior_path_planner/virtual_wall/lane_change_left": (
        "planning_virtual_wall_lane_change_left",
        "PlanningVirtualWallLaneChangeLeft",
    ),
    "/planning/scenario_planning/lane_driving/behavior_planning/behavior_path_planner/virtual_wall/lane_change_right": (
        "planning_virtual_wall_lane_change_right",
        "PlanningVirtualWallLaneChangeRight",
    ),
    "/planning/scenario_planning/lane_driving/behavior_planning/behavior_path_planner/virtual_wall/static_obstacle_avoidance": (
        "planning_virtual_wall_static_obstacle_avoidance",
        "PlanningVirtualWallStaticObstacleAvoidance",
    ),
    "/planning/scenario_planning/lane_driving/behavior_planning/behavior_velocity_planner/debug/detection_area": (
        "planning_debug_detection_area",
        "PlanningDebugDetectionArea",
    ),
    "/planning/scenario_planning/lane_driving/behavior_planning/behavior_velocity_planner/debug/intersection": (
        "planning_debug_intersection",
        "PlanningDebugIntersection",
    ),
    "/planning/scenario_planning/lane_driving/behavior_planning/behavior_velocity_planner/debug/no_stopping_area": (
        "planning_debug_no_stopping_area",
        "PlanningDebugNoStoppingArea",
    ),
    "/planning/scenario_planning/lane_driving/behavior_planning/behavior_velocity_planner/virtual_wall/crosswalk": (
        "planning_virtual_wall_crosswalk",
        "PlanningVirtualWallCrosswalk",
    ),
    "/planning/scenario_planning/lane_driving/behavior_planning/behavior_velocity_planner/virtual_wall/detection_area": (
        "planning_virtual_wall_detection_area",
        "PlanningVirtualWallDetectionArea",
    ),
    "/planning/scenario_planning/lane_driving/behavior_planning/behavior_velocity_planner/virtual_wall/intersection": (
        "planning_virtual_wall_intersection",
        "PlanningVirtualWallIntersection",
    ),
    "/planning/scenario_planning/lane_driving/behavior_planning/behavior_velocity_planner/virtual_wall/no_stopping_area": (
        "planning_virtual_wall_no_stopping_area",
        "PlanningVirtualWallNoStoppingArea",
    ),
    "/planning/scenario_planning/lane_driving/behavior_planning/behavior_velocity_planner/virtual_wall/speed_bump": (
        "planning_virtual_wall_speed_bump",
        "PlanningVirtualWallSpeedBump",
    ),
    "/planning/scenario_planning/lane_driving/behavior_planning/behavior_velocity_planner/virtual_wall/stop_line": (
        "planning_virtual_wall_stop_line",
        "PlanningVirtualWallStopLine",
    ),
    "/planning/scenario_planning/lane_driving/behavior_planning/behavior_velocity_planner/virtual_wall/traffic_light": (
        "planning_virtual_wall_traffic_light",
        "PlanningVirtualWallTrafficLight",
    ),
    "/planning/scenario_planning/lane_driving/motion_planning/motion_velocity_planner/dynamic_obstacle_stop/virtual_walls": (
        "planning_dynamic_obstacle_stop_virtual_walls",
        "PlanningDynamicObstacleStopVirtualWalls",
    ),
    "/planning/scenario_planning/lane_driving/motion_planning/motion_velocity_planner/obstacle_velocity_limiter/virtual_walls": (
        "planning_obstacle_velocity_limiter_virtual_walls",
        "PlanningObstacleVelocityLimiterVirtualWalls",
    ),
    "/planning/scenario_planning/lane_driving/motion_planning/obstacle_cruise_planner/debug/cruise_planning_info": (
        "planning_debug_cruise_planning_info",
        "PlanningDebugCruisePlanningInfo",
    ),
    "/planning/scenario_planning/lane_driving/motion_planning/obstacle_cruise_planner/debug/marker": (
        "planning_debug_marker",
        "PlanningDebugMarker",
    ),
    "/planning/scenario_planning/lane_driving/motion_planning/obstacle_cruise_planner/virtual_wall/cruise": (
        "planning_virtual_wall_cruise",
        "PlanningVirtualWallCruise",
    ),
    "/planning/scenario_planning/lane_driving/motion_planning/obstacle_cruise_planner/virtual_wall/slow_down": (
        "planning_virtual_wall_slow_down",
        "PlanningVirtualWallSlowDown",
    ),
    "/planning/scenario_planning/lane_driving/motion_planning/obstacle_cruise_planner/virtual_wall/stop": (
        "planning_virtual_wall_stop",
        "PlanningVirtualWallStop",
    ),
    "/planning/scenario_planning/lane_driving/trajectory": (
        "planning_lane_driving_trajectory",
        "PlanningLaneDrivingTrajectory",
    ),
    "/planning/scenario_planning/max_velocity": (
        "planning_scenario_planning_max_velocity",
        "PlanningScenarioPlanningMaxVelocity",
    ),
    "/planning/scenario_planning/scenario_selector/trajectory": (
        "planning_scenario_selector_trajectory",
        "PlanningScenarioSelectorTrajectory",
    ),
    "/planning/scenario_planning/trajectory": (
        "planning_scenario_planning_trajectory",
        "PlanningScenarioPlanningTrajectory",
    ),
    "/planning/scenario_planning/validator/trajectory": (
        "planning_validator_trajectory",
        "PlanningValidatorTrajectory",
    ),
    "/planning/scenario_planning/velocity_smoother/trajectory": (
        "planning_velocity_smoother_trajectory",
        "PlanningVelocitySmootherTrajectory",
    ),
    "/planning/steering_factor/static_obstacle_avoidance": (
        "planning_steering_factor_static_obstacle_avoidance",
        "PlanningSteeringFactorStaticObstacleAvoidance",
    ),
    "/planning/velocity_factors/static_obstacle_avoidance": (
        "planning_velocity_factors_static_obstacle_avoidance",
        "PlanningVelocityFactorsStaticObstacleAvoidance",
    ),
    "/sensing/camera/frontcenter/camera_info": (
        "sensing_frontcenter_camera_info",
        "SensingFrontcenterCameraInfo",
    ),
    "/sensing/camera/frontcenter/image_raw": (
        "sensing_frontcenter_image_raw",
        "SensingFrontcenterImageRaw",
    ),
    "/sensing/gnss/fixed": ("sensing_gnss_fixed", "SensingGnssFixed"),
    "/sensing/gnss/pose_with_covariance": (
        "sensing_gnss_pose_with_covariance",
        "SensingGnssPoseWithCovariance",
    ),
    "/sensing/imu/imu_data": ("sensing_imu_imu_data", "SensingImuImuData"),
    "/sensing/lidar/concatenated/pointcloud": (
        "sensing_concatenated_pointcloud",
        "SensingConcatenatedPointcloud",
    ),
    "/sensing/vehicle_velocity_converter/twist_with_covariance": (
        "sensing_vehicle_velocity_converter_twist_with_covariance",
        "SensingVehicleVelocityConverterTwistWithCovariance",
    ),
    "/system/fail_safe/mrm_state": (
        "system_fail_safe_mrm_state",
        "SystemFailSafeMrmState",
    ),
    "/system/operation_mode/state": (
        "system_operation_mode_state",
        "SystemOperationModeState",
    ),
    "/tf": ("tf", "Tf"),
    "/tf_static": ("tf_static", "TfStatic"),
    "/vehicle/sensor/fix": ("vehicle_sensor_fix", "VehicleSensorFix"),
    "/vehicle/sensor/imu1": ("vehicle_sensor_imu1", "VehicleSensorImu1"),
    "/vehicle/status/control_mode": ("failure_mode", "FailureModeDetection"),
    "/vehicle/status/gear_status": (
        "vehicle_status_gear_status",
        "VehicleStatusGearStatus",
    ),
    "/vehicle/status/steering_status": (
        "vehicle_status_steering_status",
        "VehicleStatusSteeringStatus",
    ),
    "/vehicle/status/velocity_status": (
        "vehicle_status_velocity_status",
        "VehicleStatusVelocityStatus",
    ),
}

EXTRACTORS = MappingProxyType(
    {
        topic: getattr(import_module(f".{module}", __name__), class_name)
        for topic, (module, class_name) in _TOPIC_CLASSES.items()
    }
)


def build_extractors(topics: Iterable[str] | None = None) -> dict:
    """Create fresh instances in the format accepted by ROS2.ros_bag_extract.

    Keys are the full topic names; pass [] for an empty selection. Unknown topics
    raise before any message is processed. Use one call per time window.
    """
    if isinstance(topics, str):
        raise TypeError("Pass a sequence of topic names, not a single string.")

    selected = list(EXTRACTORS if topics is None else topics)

    unknown = set(selected) - EXTRACTORS.keys()

    if unknown:
        raise ValueError(f"unregistered ROS topics: {sorted(unknown)}")

    return {topic: (topic, EXTRACTORS[topic]()) for topic in selected}


__all__ = [
    "EXTRACTORS",
    "build_extractors",
    "FeatureExtractor",
    "TopicFeatureExtractor",
    "TopicFeatures",
    "Ego",
    "EgoFeatures",
    "FailureModeDetection",
    "FailureModeFeatures",
]
