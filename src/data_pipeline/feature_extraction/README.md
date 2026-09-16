# ROS-Topic-Extraktoren

Alle 155 Topics aus der referenzierten EDGAR-Aufzeichnung haben eine eigene Klasse und Python-Datei. Die konkreten Feldzuordnungen stammen aus den eingebetteten Nachrichtenschemas, nicht aus einem angenommenen aktuellen Autoware-Release.

Gemeinsame Schnittstelle: `process(message)`, für Nachrichten ohne eigenen Zeitstempel `process(message, timestamp_ns=record.log_time)`, anschließend `finalize()`. `ROS2.ros_bag_extract` übergibt die Aufnahmezeit automatisch. `timestamps_ns`, `frame_ids` und `timestamp_sources` beschreiben die Zuordnung jeder Stichprobe; das Zeitfenster des MCAP-Lesers verwendet die Aufnahmezeit und ein exklusives Ende.

Numerische Merkmale sind über `result.numeric[name]` beziehungsweise `result.<name>` als `NumericSeries` verfügbar (`values()`, `mean()`, `min()`, `max()`, `std()`). Kategorien, IDs und strukturierte Arrays stehen in `result.records[name]`. IDs und Nanosekundenzeitstempel werden nicht in float64 umgewandelt. Nicht verfügbare numerische Merkmale bleiben NaN; Statistiken ignorieren sie nicht stillschweigend. Die Arrays und verschachtelten Ergebnisdatensätze sind schreibgeschützt. `finalize()` ist wiederholbar; danach ist die Instanz geschlossen.

```python
from data_pipeline.feature_extraction import build_extractors
from data_pipeline.ros import ROS2

results = ROS2().ros_bag_extract(
    bag_path,
    build_extractors([
        "/localization/kinematic_state",
        "/vehicle/status/control_mode",
        "/perception/object_recognition/tracking/objects",
        "/planning/scenario_planning/trajectory",
    ]),
    start_ns=start_ns,
    end_ns=end_ns,
)
velocity = results["/localization/kinematic_state"].longitudinal_velocity
print(velocity.mean())
```

`build_extractors()` ohne Argument umfasst alle Topics; für große Bags sind gezielte Auswahl und kurze Zeitfenster sinnvoll. Alte Imports unter `data_pipeline.feature_extractors` bleiben für `Ego`, `FailureModeDetection` und `FeatureExtractor` verfügbar.

## Aussagegrenzen

- Die Extraktoren arbeiten pro Topic. Synchronisation, Ego-relative Transformation, TTC/PET/DRAC, echter Track-ID-Wechsel, Deadlock-Labels und VLM-Interpretation benötigen weitere Verarbeitung.
- Objekt- und Pfadgeometrie bleibt im publizierten Koordinatensystem. `first_stop_path_distance_m` wird ab dem ersten Pfadpunkt gemessen, nicht ab der Ego-Position.
- Bild- und PointCloud2-Extraktoren liefern Metadaten und Layout-Prüfungen. Sie speichern keine großen Binärdaten und behaupten keine visuelle oder räumliche Semantik. OccupancyGrid-Werte werden ohne angenommene Belegungsschwelle zusammengefasst.
- Marker sind Visualisierungs-Updates inklusive DELETE/DELETEALL. Markerzahl ist keine Hinderniszahl und eine Virtual Wall allein kein belegter Emergency-Eingriff.
- Für MarkerArray, TFMessage und unstamped Statusnachrichten wird die MCAP-Aufnahmezeit verwendet; individuelle Marker-/Transform-Zeitstempel bleiben in den Records.
- Betriebsmodi, Freigaben, Diagnosen und Lichtbefehle werden als gemeldete Zustände erhalten. Manuelle Fahrt ist kein Fehlerlabel; ein Lichtbefehl betrifft EDGAR und ist keine Fahrzeugrückmeldung.
- Debug-MultiArrays behalten ihre Daten und Layout-Bezeichnungen. Unbekannten Array-Indizes werden keine erfundenen Bedeutungen zugeordnet.
- Ungültige/fehlende optionale Control-Werte müssen zusammen mit den `is_defined_*`-Flags interpretiert werden. `use_constraints` bestimmt die Gültigkeit der VelocityLimit-Grenzen.

## Zuordnung

| ROS-Topic | Nachrichtentyp | Datei / Klasse |
|---|---|---|
| `/api/autoware/get/emergency` | `tier4_external_api_msgs/msg/Emergency` | [api_get_emergency.py](api_get_emergency.py) — `ApiGetEmergency` |
| `/api/autoware/get/engage` | `autoware_vehicle_msgs/msg/Engage` | [api_get_engage.py](api_get_engage.py) — `ApiGetEngage` |
| `/api/external/get/rtc_status` | `tier4_rtc_msgs/msg/CooperateStatusArray` | [api_get_rtc_status.py](api_get_rtc_status.py) — `ApiGetRtcStatus` |
| `/api/operation_mode/state` | `autoware_adapi_v1_msgs/msg/OperationModeState` | [api_operation_mode_state.py](api_operation_mode_state.py) — `ApiOperationModeState` |
| `/api/planning/velocity_factors` | `autoware_adapi_v1_msgs/msg/VelocityFactorArray` | [api_planning_velocity_factors.py](api_planning_velocity_factors.py) — `ApiPlanningVelocityFactors` |
| `/autoware_orientation` | `autoware_sensing_msgs/msg/GnssInsOrientationStamped` | [autoware_orientation.py](autoware_orientation.py) — `AutowareOrientation` |
| `/control/autonomous_emergency_braking/virtual_wall` | `visualization_msgs/msg/MarkerArray` | [control_autonomous_emergency_braking_virtual_wall.py](control_autonomous_emergency_braking_virtual_wall.py) — `ControlAutonomousEmergencyBrakingVirtualWall` |
| `/control/command/control_cmd` | `autoware_control_msgs/msg/Control` | [control_command_control_cmd.py](control_command_control_cmd.py) — `ControlCommandControlCmd` |
| `/control/command/emergency_cmd` | `tier4_vehicle_msgs/msg/VehicleEmergencyStamped` | [control_command_emergency_cmd.py](control_command_emergency_cmd.py) — `ControlCommandEmergencyCmd` |
| `/control/command/gear_cmd` | `autoware_vehicle_msgs/msg/GearCommand` | [control_command_gear_cmd.py](control_command_gear_cmd.py) — `ControlCommandGearCmd` |
| `/control/command/hazard_lights_cmd` | `autoware_vehicle_msgs/msg/HazardLightsCommand` | [control_command_hazard_lights_cmd.py](control_command_hazard_lights_cmd.py) — `ControlCommandHazardLightsCmd` |
| `/control/command/turn_indicators_cmd` | `autoware_vehicle_msgs/msg/TurnIndicatorsCommand` | [control_command_turn_indicators_cmd.py](control_command_turn_indicators_cmd.py) — `ControlCommandTurnIndicatorsCmd` |
| `/control/control_validator/virtual_wall` | `visualization_msgs/msg/MarkerArray` | [control_control_validator_virtual_wall.py](control_control_validator_virtual_wall.py) — `ControlControlValidatorVirtualWall` |
| `/control/current_gate_mode` | `tier4_control_msgs/msg/GateMode` | [control_current_gate_mode.py](control_current_gate_mode.py) — `ControlCurrentGateMode` |
| `/control/shift_decider/gear_cmd` | `autoware_vehicle_msgs/msg/GearCommand` | [control_shift_decider_gear_cmd.py](control_shift_decider_gear_cmd.py) — `ControlShiftDeciderGearCmd` |
| `/control/trajectory_follower/control_cmd` | `autoware_control_msgs/msg/Control` | [control_trajectory_follower_control_cmd.py](control_trajectory_follower_control_cmd.py) — `ControlTrajectoryFollowerControlCmd` |
| `/control/trajectory_follower/lateral/diagnostic` | `tier4_debug_msgs/msg/Float32MultiArrayStamped` | [control_lateral_diagnostic.py](control_lateral_diagnostic.py) — `ControlLateralDiagnostic` |
| `/control/trajectory_follower/lateral/predicted_trajectory` | `autoware_planning_msgs/msg/Trajectory` | [control_lateral_predicted_trajectory.py](control_lateral_predicted_trajectory.py) — `ControlLateralPredictedTrajectory` |
| `/control/trajectory_follower/longitudinal/diagnostic` | `tier4_debug_msgs/msg/Float32MultiArrayStamped` | [control_longitudinal_diagnostic.py](control_longitudinal_diagnostic.py) — `ControlLongitudinalDiagnostic` |
| `/control/trajectory_follower/longitudinal/slope_angle` | `tier4_debug_msgs/msg/Float32MultiArrayStamped` | [control_longitudinal_slope_angle.py](control_longitudinal_slope_angle.py) — `ControlLongitudinalSlopeAngle` |
| `/control/trajectory_follower/longitudinal/stop_reason` | `visualization_msgs/msg/Marker` | [control_longitudinal_stop_reason.py](control_longitudinal_stop_reason.py) — `ControlLongitudinalStopReason` |
| `/control/vehicle_cmd_gate/operation_mode` | `autoware_adapi_v1_msgs/msg/OperationModeState` | [control_vehicle_cmd_gate_operation_mode.py](control_vehicle_cmd_gate_operation_mode.py) — `ControlVehicleCmdGateOperationMode` |
| `/diagnostics` | `diagnostic_msgs/msg/DiagnosticArray` | [diagnostics.py](diagnostics.py) — `Diagnostics` |
| `/diagnostics/actuators` | `diagnostic_msgs/msg/DiagnosticArray` | [diagnostics_actuators.py](diagnostics_actuators.py) — `DiagnosticsActuators` |
| `/edgar/can/gateway_states` | `tum_edgar_can_msgs/msg/TUMEdgarGatewayStates` | [edgar_can_gateway_states.py](edgar_can_gateway_states.py) — `EdgarCanGatewayStates` |
| `/edgar/can/gps_vw` | `sensor_msgs/msg/NavSatFix` | [edgar_can_gps_vw.py](edgar_can_gps_vw.py) — `EdgarCanGpsVw` |
| `/edgar/can/heading_vw` | `tum_edgar_can_msgs/msg/TUMEdgarGPSHeading` | [edgar_can_heading_vw.py](edgar_can_heading_vw.py) — `EdgarCanHeadingVw` |
| `/edgar/can/lane_change_assist_left_state` | `std_msgs/msg/Bool` | [edgar_can_lane_change_assist_left_state.py](edgar_can_lane_change_assist_left_state.py) — `EdgarCanLaneChangeAssistLeftState` |
| `/edgar/can/lane_change_assist_right_state` | `std_msgs/msg/Bool` | [edgar_can_lane_change_assist_right_state.py](edgar_can_lane_change_assist_right_state.py) — `EdgarCanLaneChangeAssistRightState` |
| `/edgar/can/motion_vw` | `tum_edgar_can_msgs/msg/TUMEdgarMotion` | [edgar_can_motion_vw.py](edgar_can_motion_vw.py) — `EdgarCanMotionVw` |
| `/edgar/can/powertrain1` | `tum_edgar_can_msgs/msg/TUMEdgarPowertrain1` | [edgar_can_powertrain1.py](edgar_can_powertrain1.py) — `EdgarCanPowertrain1` |
| `/edgar/can/steering_vw` | `tum_edgar_can_msgs/msg/TUMEdgarSteering` | [edgar_can_steering_vw.py](edgar_can_steering_vw.py) — `EdgarCanSteeringVw` |
| `/edgar/can/traffic_signs` | `tum_edgar_can_msgs/msg/TUMEdgarTrafficSigns` | [edgar_can_traffic_signs.py](edgar_can_traffic_signs.py) — `EdgarCanTrafficSigns` |
| `/edgar/can/wheelspeed_vw` | `tum_edgar_can_msgs/msg/TUMEdgarWheelspeed` | [edgar_can_wheelspeed_vw.py](edgar_can_wheelspeed_vw.py) — `EdgarCanWheelspeedVw` |
| `/edgar/hardware/diagnostics` | `diagnostic_msgs/msg/DiagnosticStatus` | [edgar_hardware_diagnostics.py](edgar_hardware_diagnostics.py) — `EdgarHardwareDiagnostics` |
| `/edgar/perception/can_objects` | `autoware_perception_msgs/msg/DetectedObjects` | [edgar_perception_can_objects.py](edgar_perception_can_objects.py) — `EdgarPerceptionCanObjects` |
| `/edgar/perception/can_objects/debug` | `autoware_perception_msgs/msg/DetectedObjects` | [edgar_can_objects_debug.py](edgar_can_objects_debug.py) — `EdgarCanObjectsDebug` |
| `/edgar/sensor/camera/basler/frontcenter/camera_info` | `sensor_msgs/msg/CameraInfo` | [edgar_frontcenter_camera_info.py](edgar_frontcenter_camera_info.py) — `EdgarFrontcenterCameraInfo` |
| `/edgar/sensor/camera/basler/frontcenter/camera_info_long` | `sensor_msgs/msg/CameraInfo` | [edgar_frontcenter_camera_info_long.py](edgar_frontcenter_camera_info_long.py) — `EdgarFrontcenterCameraInfoLong` |
| `/edgar/sensor/camera/basler/frontcenter/image_resized_compressed` | `sensor_msgs/msg/CompressedImage` | [edgar_frontcenter_image_resized_compressed.py](edgar_frontcenter_image_resized_compressed.py) — `EdgarFrontcenterImageResizedCompressed` |
| `/edgar/sensor/camera/basler/frontcenter/image_resized_long_compressed` | `sensor_msgs/msg/CompressedImage` | [edgar_frontcenter_image_resized_long_compressed.py](edgar_frontcenter_image_resized_long_compressed.py) — `EdgarFrontcenterImageResizedLongCompressed` |
| `/edgar/sensor/camera/basler/frontcenterreal/camera_info` | `sensor_msgs/msg/CameraInfo` | [edgar_frontcenterreal_camera_info.py](edgar_frontcenterreal_camera_info.py) — `EdgarFrontcenterrealCameraInfo` |
| `/edgar/sensor/camera/basler/frontcenterreal/image_resized_compressed` | `sensor_msgs/msg/CompressedImage` | [edgar_frontcenterreal_image_resized_compressed.py](edgar_frontcenterreal_image_resized_compressed.py) — `EdgarFrontcenterrealImageResizedCompressed` |
| `/edgar/sensor/camera/basler/frontleft/camera_info` | `sensor_msgs/msg/CameraInfo` | [edgar_frontleft_camera_info.py](edgar_frontleft_camera_info.py) — `EdgarFrontleftCameraInfo` |
| `/edgar/sensor/camera/basler/frontleft/image_resized_compressed` | `sensor_msgs/msg/CompressedImage` | [edgar_frontleft_image_resized_compressed.py](edgar_frontleft_image_resized_compressed.py) — `EdgarFrontleftImageResizedCompressed` |
| `/edgar/sensor/camera/basler/frontright/camera_info` | `sensor_msgs/msg/CameraInfo` | [edgar_frontright_camera_info.py](edgar_frontright_camera_info.py) — `EdgarFrontrightCameraInfo` |
| `/edgar/sensor/camera/basler/frontright/image_resized_compressed` | `sensor_msgs/msg/CompressedImage` | [edgar_frontright_image_resized_compressed.py](edgar_frontright_image_resized_compressed.py) — `EdgarFrontrightImageResizedCompressed` |
| `/edgar/sensor/camera/basler/rearcenter/camera_info` | `sensor_msgs/msg/CameraInfo` | [edgar_rearcenter_camera_info.py](edgar_rearcenter_camera_info.py) — `EdgarRearcenterCameraInfo` |
| `/edgar/sensor/camera/basler/rearcenter/image_resized_compressed` | `sensor_msgs/msg/CompressedImage` | [edgar_rearcenter_image_resized_compressed.py](edgar_rearcenter_image_resized_compressed.py) — `EdgarRearcenterImageResizedCompressed` |
| `/edgar/sensor/camera/basler/rearleft/camera_info` | `sensor_msgs/msg/CameraInfo` | [edgar_rearleft_camera_info.py](edgar_rearleft_camera_info.py) — `EdgarRearleftCameraInfo` |
| `/edgar/sensor/camera/basler/rearleft/image_resized_compressed` | `sensor_msgs/msg/CompressedImage` | [edgar_rearleft_image_resized_compressed.py](edgar_rearleft_image_resized_compressed.py) — `EdgarRearleftImageResizedCompressed` |
| `/edgar/sensor/camera/basler/rearright/camera_info` | `sensor_msgs/msg/CameraInfo` | [edgar_rearright_camera_info.py](edgar_rearright_camera_info.py) — `EdgarRearrightCameraInfo` |
| `/edgar/sensor/camera/basler/rearright/image_resized_compressed` | `sensor_msgs/msg/CompressedImage` | [edgar_rearright_image_resized_compressed.py](edgar_rearright_image_resized_compressed.py) — `EdgarRearrightImageResizedCompressed` |
| `/edgar/sensor/gnss/novatel/center/bestgnsspos` | `novatel_oem7_msgs/msg/BESTGNSSPOS` | [edgar_center_bestgnsspos.py](edgar_center_bestgnsspos.py) — `EdgarCenterBestgnsspos` |
| `/edgar/sensor/gnss/novatel/center/bestpos` | `novatel_oem7_msgs/msg/BESTPOS` | [edgar_center_bestpos.py](edgar_center_bestpos.py) — `EdgarCenterBestpos` |
| `/edgar/sensor/gnss/novatel/center/bestvel` | `novatel_oem7_msgs/msg/BESTVEL` | [edgar_center_bestvel.py](edgar_center_bestvel.py) — `EdgarCenterBestvel` |
| `/edgar/sensor/gnss/novatel/center/imu` | `sensor_msgs/msg/Imu` | [edgar_center_imu.py](edgar_center_imu.py) — `EdgarCenterImu` |
| `/edgar/sensor/gnss/novatel/center/inspva` | `novatel_oem7_msgs/msg/INSPVA` | [edgar_center_inspva.py](edgar_center_inspva.py) — `EdgarCenterInspva` |
| `/edgar/sensor/gnss/novatel/center/insstdev` | `novatel_oem7_msgs/msg/INSSTDEV` | [edgar_center_insstdev.py](edgar_center_insstdev.py) — `EdgarCenterInsstdev` |
| `/edgar/sensor/gnss/novatel/center/rawimu` | `sensor_msgs/msg/Imu` | [edgar_center_rawimu.py](edgar_center_rawimu.py) — `EdgarCenterRawimu` |
| `/edgar/statusmonitor/diagnostics` | `diagnostic_msgs/msg/DiagnosticArray` | [edgar_statusmonitor_diagnostics.py](edgar_statusmonitor_diagnostics.py) — `EdgarStatusmonitorDiagnostics` |
| `/localization/acceleration` | `geometry_msgs/msg/AccelWithCovarianceStamped` | [localization_acceleration.py](localization_acceleration.py) — `LocalizationAcceleration` |
| `/localization/kinematic_state` | `nav_msgs/msg/Odometry` | [ego.py](ego.py) — `Ego` |
| `/localization/pose_estimator/exe_time_ms` | `tier4_debug_msgs/msg/Float32Stamped` | [localization_pose_estimator_exe_time_ms.py](localization_pose_estimator_exe_time_ms.py) — `LocalizationPoseEstimatorExeTimeMs` |
| `/localization/pose_estimator/initial_pose_with_covariance` | `geometry_msgs/msg/PoseWithCovarianceStamped` | [localization_pose_estimator_initial_pose_with_covariance.py](localization_pose_estimator_initial_pose_with_covariance.py) — `LocalizationPoseEstimatorInitialPoseWithCovariance` |
| `/localization/pose_estimator/initial_to_result_distance` | `tier4_debug_msgs/msg/Float32Stamped` | [localization_pose_estimator_initial_to_result_distance.py](localization_pose_estimator_initial_to_result_distance.py) — `LocalizationPoseEstimatorInitialToResultDistance` |
| `/localization/pose_estimator/initial_to_result_distance_new` | `tier4_debug_msgs/msg/Float32Stamped` | [localization_pose_estimator_initial_to_result_distance_new.py](localization_pose_estimator_initial_to_result_distance_new.py) — `LocalizationPoseEstimatorInitialToResultDistanceNew` |
| `/localization/pose_estimator/initial_to_result_distance_old` | `tier4_debug_msgs/msg/Float32Stamped` | [localization_pose_estimator_initial_to_result_distance_old.py](localization_pose_estimator_initial_to_result_distance_old.py) — `LocalizationPoseEstimatorInitialToResultDistanceOld` |
| `/localization/pose_estimator/iteration_num` | `tier4_debug_msgs/msg/Int32Stamped` | [localization_pose_estimator_iteration_num.py](localization_pose_estimator_iteration_num.py) — `LocalizationPoseEstimatorIterationNum` |
| `/localization/pose_estimator/ndt_scan_matcher/pose_with_covariance` | `geometry_msgs/msg/PoseWithCovarianceStamped` | [localization_ndt_scan_matcher_pose_with_covariance.py](localization_ndt_scan_matcher_pose_with_covariance.py) — `LocalizationNdtScanMatcherPoseWithCovariance` |
| `/localization/pose_estimator/points_aligned` | `sensor_msgs/msg/PointCloud2` | [localization_pose_estimator_points_aligned.py](localization_pose_estimator_points_aligned.py) — `LocalizationPoseEstimatorPointsAligned` |
| `/localization/pose_estimator/pose_covariance_modifier_node/debug/gnss_position_stddev` | `std_msgs/msg/Float64` | [localization_debug_gnss_position_stddev.py](localization_debug_gnss_position_stddev.py) — `LocalizationDebugGnssPositionStddev` |
| `/localization/pose_estimator/pose_covariance_modifier_node/selected_pose_type` | `std_msgs/msg/String` | [localization_pose_covariance_modifier_node_selected_pose_type.py](localization_pose_covariance_modifier_node_selected_pose_type.py) — `LocalizationPoseCovarianceModifierNodeSelectedPoseType` |
| `/localization/pose_estimator/pose_with_covariance` | `geometry_msgs/msg/PoseWithCovarianceStamped` | [localization_pose_estimator_pose_with_covariance.py](localization_pose_estimator_pose_with_covariance.py) — `LocalizationPoseEstimatorPoseWithCovariance` |
| `/localization/pose_estimator/transform_probability` | `tier4_debug_msgs/msg/Float32Stamped` | [localization_pose_estimator_transform_probability.py](localization_pose_estimator_transform_probability.py) — `LocalizationPoseEstimatorTransformProbability` |
| `/localization/pose_twist_fusion_filter/kinematic_state` | `nav_msgs/msg/Odometry` | [localization_pose_twist_fusion_filter_kinematic_state.py](localization_pose_twist_fusion_filter_kinematic_state.py) — `LocalizationPoseTwistFusionFilterKinematicState` |
| `/localization/pose_twist_fusion_filter/pose` | `geometry_msgs/msg/PoseStamped` | [localization_pose_twist_fusion_filter_pose.py](localization_pose_twist_fusion_filter_pose.py) — `LocalizationPoseTwistFusionFilterPose` |
| `/localization/pose_twist_fusion_filter/twist_with_covariance` | `geometry_msgs/msg/TwistWithCovarianceStamped` | [localization_pose_twist_fusion_filter_twist_with_covariance.py](localization_pose_twist_fusion_filter_twist_with_covariance.py) — `LocalizationPoseTwistFusionFilterTwistWithCovariance` |
| `/localization/pose_with_covariance` | `geometry_msgs/msg/PoseWithCovarianceStamped` | [localization_pose_with_covariance.py](localization_pose_with_covariance.py) — `LocalizationPoseWithCovariance` |
| `/localization/twist_estimator/twist_with_covariance` | `geometry_msgs/msg/TwistWithCovarianceStamped` | [localization_twist_estimator_twist_with_covariance.py](localization_twist_estimator_twist_with_covariance.py) — `LocalizationTwistEstimatorTwistWithCovariance` |
| `/localization/twist_estimator/twist_with_covariance_raw` | `geometry_msgs/msg/TwistWithCovarianceStamped` | [localization_twist_estimator_twist_with_covariance_raw.py](localization_twist_estimator_twist_with_covariance_raw.py) — `LocalizationTwistEstimatorTwistWithCovarianceRaw` |
| `/perception/object_recognition/detection/bevfusion/objects` | `autoware_perception_msgs/msg/DetectedObjects` | [perception_bevfusion_objects.py](perception_bevfusion_objects.py) — `PerceptionBevfusionObjects` |
| `/perception/object_recognition/detection/bevfusion/validation/objects` | `autoware_perception_msgs/msg/DetectedObjects` | [perception_validation_objects.py](perception_validation_objects.py) — `PerceptionValidationObjects` |
| `/perception/object_recognition/detection/clustering/objects` | `autoware_perception_msgs/msg/DetectedObjects` | [perception_clustering_objects.py](perception_clustering_objects.py) — `PerceptionClusteringObjects` |
| `/perception/object_recognition/detection/objects` | `autoware_perception_msgs/msg/DetectedObjects` | [perception_detection_objects.py](perception_detection_objects.py) — `PerceptionDetectionObjects` |
| `/perception/object_recognition/objects` | `autoware_perception_msgs/msg/PredictedObjects` | [perception_object_recognition_objects.py](perception_object_recognition_objects.py) — `PerceptionObjectRecognitionObjects` |
| `/perception/object_recognition/prediction/maneuver` | `visualization_msgs/msg/MarkerArray` | [perception_prediction_maneuver.py](perception_prediction_maneuver.py) — `PerceptionPredictionManeuver` |
| `/perception/object_recognition/prediction/objects` | `autoware_perception_msgs/msg/PredictedObjects` | [perception_prediction_objects.py](perception_prediction_objects.py) — `PerceptionPredictionObjects` |
| `/perception/object_recognition/tracking/objects` | `autoware_perception_msgs/msg/TrackedObjects` | [perception_tracking_objects.py](perception_tracking_objects.py) — `PerceptionTrackingObjects` |
| `/perception/obstacle_segmentation/pointcloud` | `sensor_msgs/msg/PointCloud2` | [perception_obstacle_segmentation_pointcloud.py](perception_obstacle_segmentation_pointcloud.py) — `PerceptionObstacleSegmentationPointcloud` |
| `/perception/occupancy_grid_map/map` | `nav_msgs/msg/OccupancyGrid` | [perception_occupancy_grid_map_map.py](perception_occupancy_grid_map_map.py) — `PerceptionOccupancyGridMapMap` |
| `/perception/traffic_light_recognition/frontcenter/classification/traffic_signals` | `tier4_perception_msgs/msg/TrafficLightArray` | [perception_classification_traffic_signals.py](perception_classification_traffic_signals.py) — `PerceptionClassificationTrafficSignals` |
| `/perception/traffic_light_recognition/frontcenter_long/classification/traffic_signals` | `tier4_perception_msgs/msg/TrafficLightArray` | [perception_frontcenter_long_classification_traffic_signals.py](perception_frontcenter_long_classification_traffic_signals.py) — `PerceptionFrontcenterLongClassificationTrafficSignals` |
| `/perception/traffic_light_recognition/traffic_signals` | `autoware_perception_msgs/msg/TrafficLightGroupArray` | [perception_traffic_light_recognition_traffic_signals.py](perception_traffic_light_recognition_traffic_signals.py) — `PerceptionTrafficLightRecognitionTrafficSignals` |
| `/planning/auto_mode_status/static_obstacle_avoidance_left` | `tier4_rtc_msgs/msg/AutoModeStatus` | [planning_auto_mode_status_static_obstacle_avoidance_left.py](planning_auto_mode_status_static_obstacle_avoidance_left.py) — `PlanningAutoModeStatusStaticObstacleAvoidanceLeft` |
| `/planning/auto_mode_status/static_obstacle_avoidance_right` | `tier4_rtc_msgs/msg/AutoModeStatus` | [planning_auto_mode_status_static_obstacle_avoidance_right.py](planning_auto_mode_status_static_obstacle_avoidance_right.py) — `PlanningAutoModeStatusStaticObstacleAvoidanceRight` |
| `/planning/cooperate_status/static_obstacle_avoidance_left` | `tier4_rtc_msgs/msg/CooperateStatusArray` | [planning_cooperate_status_static_obstacle_avoidance_left.py](planning_cooperate_status_static_obstacle_avoidance_left.py) — `PlanningCooperateStatusStaticObstacleAvoidanceLeft` |
| `/planning/cooperate_status/static_obstacle_avoidance_right` | `tier4_rtc_msgs/msg/CooperateStatusArray` | [planning_cooperate_status_static_obstacle_avoidance_right.py](planning_cooperate_status_static_obstacle_avoidance_right.py) — `PlanningCooperateStatusStaticObstacleAvoidanceRight` |
| `/planning/debug/objects_of_interest/intersection` | `visualization_msgs/msg/MarkerArray` | [planning_objects_of_interest_intersection.py](planning_objects_of_interest_intersection.py) — `PlanningObjectsOfInterestIntersection` |
| `/planning/debug/objects_of_interest/obstacle_cruise_planner` | `visualization_msgs/msg/MarkerArray` | [planning_objects_of_interest_obstacle_cruise_planner.py](planning_objects_of_interest_obstacle_cruise_planner.py) — `PlanningObjectsOfInterestObstacleCruisePlanner` |
| `/planning/debug/objects_of_interest/static_obstacle_avoidance_left` | `visualization_msgs/msg/MarkerArray` | [planning_objects_of_interest_static_obstacle_avoidance_left.py](planning_objects_of_interest_static_obstacle_avoidance_left.py) — `PlanningObjectsOfInterestStaticObstacleAvoidanceLeft` |
| `/planning/debug/objects_of_interest/static_obstacle_avoidance_right` | `visualization_msgs/msg/MarkerArray` | [planning_objects_of_interest_static_obstacle_avoidance_right.py](planning_objects_of_interest_static_obstacle_avoidance_right.py) — `PlanningObjectsOfInterestStaticObstacleAvoidanceRight` |
| `/planning/path_candidate/lane_change_left` | `autoware_planning_msgs/msg/Path` | [planning_path_candidate_lane_change_left.py](planning_path_candidate_lane_change_left.py) — `PlanningPathCandidateLaneChangeLeft` |
| `/planning/path_candidate/lane_change_right` | `autoware_planning_msgs/msg/Path` | [planning_path_candidate_lane_change_right.py](planning_path_candidate_lane_change_right.py) — `PlanningPathCandidateLaneChangeRight` |
| `/planning/path_candidate/static_obstacle_avoidance` | `autoware_planning_msgs/msg/Path` | [planning_path_candidate_static_obstacle_avoidance.py](planning_path_candidate_static_obstacle_avoidance.py) — `PlanningPathCandidateStaticObstacleAvoidance` |
| `/planning/path_reference/static_obstacle_avoidance` | `autoware_planning_msgs/msg/Path` | [planning_path_reference_static_obstacle_avoidance.py](planning_path_reference_static_obstacle_avoidance.py) — `PlanningPathReferenceStaticObstacleAvoidance` |
| `/planning/scenario_planning/current_max_velocity` | `tier4_planning_msgs/msg/VelocityLimit` | [planning_scenario_planning_current_max_velocity.py](planning_scenario_planning_current_max_velocity.py) — `PlanningScenarioPlanningCurrentMaxVelocity` |
| `/planning/scenario_planning/lane_driving/behavior_planning/behavior_path_planner/debug/static_obstacle_avoidance` | `visualization_msgs/msg/MarkerArray` | [planning_debug_static_obstacle_avoidance.py](planning_debug_static_obstacle_avoidance.py) — `PlanningDebugStaticObstacleAvoidance` |
| `/planning/scenario_planning/lane_driving/behavior_planning/behavior_path_planner/drivable_lanes/static_obstacle_avoidance` | `visualization_msgs/msg/MarkerArray` | [planning_drivable_lanes_static_obstacle_avoidance.py](planning_drivable_lanes_static_obstacle_avoidance.py) — `PlanningDrivableLanesStaticObstacleAvoidance` |
| `/planning/scenario_planning/lane_driving/behavior_planning/behavior_path_planner/info/static_obstacle_avoidance` | `visualization_msgs/msg/MarkerArray` | [planning_info_static_obstacle_avoidance.py](planning_info_static_obstacle_avoidance.py) — `PlanningInfoStaticObstacleAvoidance` |
| `/planning/scenario_planning/lane_driving/behavior_planning/behavior_path_planner/virtual_wall/lane_change_left` | `visualization_msgs/msg/MarkerArray` | [planning_virtual_wall_lane_change_left.py](planning_virtual_wall_lane_change_left.py) — `PlanningVirtualWallLaneChangeLeft` |
| `/planning/scenario_planning/lane_driving/behavior_planning/behavior_path_planner/virtual_wall/lane_change_right` | `visualization_msgs/msg/MarkerArray` | [planning_virtual_wall_lane_change_right.py](planning_virtual_wall_lane_change_right.py) — `PlanningVirtualWallLaneChangeRight` |
| `/planning/scenario_planning/lane_driving/behavior_planning/behavior_path_planner/virtual_wall/static_obstacle_avoidance` | `visualization_msgs/msg/MarkerArray` | [planning_virtual_wall_static_obstacle_avoidance.py](planning_virtual_wall_static_obstacle_avoidance.py) — `PlanningVirtualWallStaticObstacleAvoidance` |
| `/planning/scenario_planning/lane_driving/behavior_planning/behavior_velocity_planner/debug/detection_area` | `visualization_msgs/msg/MarkerArray` | [planning_debug_detection_area.py](planning_debug_detection_area.py) — `PlanningDebugDetectionArea` |
| `/planning/scenario_planning/lane_driving/behavior_planning/behavior_velocity_planner/debug/intersection` | `visualization_msgs/msg/MarkerArray` | [planning_debug_intersection.py](planning_debug_intersection.py) — `PlanningDebugIntersection` |
| `/planning/scenario_planning/lane_driving/behavior_planning/behavior_velocity_planner/debug/no_stopping_area` | `visualization_msgs/msg/MarkerArray` | [planning_debug_no_stopping_area.py](planning_debug_no_stopping_area.py) — `PlanningDebugNoStoppingArea` |
| `/planning/scenario_planning/lane_driving/behavior_planning/behavior_velocity_planner/virtual_wall/crosswalk` | `visualization_msgs/msg/MarkerArray` | [planning_virtual_wall_crosswalk.py](planning_virtual_wall_crosswalk.py) — `PlanningVirtualWallCrosswalk` |
| `/planning/scenario_planning/lane_driving/behavior_planning/behavior_velocity_planner/virtual_wall/detection_area` | `visualization_msgs/msg/MarkerArray` | [planning_virtual_wall_detection_area.py](planning_virtual_wall_detection_area.py) — `PlanningVirtualWallDetectionArea` |
| `/planning/scenario_planning/lane_driving/behavior_planning/behavior_velocity_planner/virtual_wall/intersection` | `visualization_msgs/msg/MarkerArray` | [planning_virtual_wall_intersection.py](planning_virtual_wall_intersection.py) — `PlanningVirtualWallIntersection` |
| `/planning/scenario_planning/lane_driving/behavior_planning/behavior_velocity_planner/virtual_wall/no_stopping_area` | `visualization_msgs/msg/MarkerArray` | [planning_virtual_wall_no_stopping_area.py](planning_virtual_wall_no_stopping_area.py) — `PlanningVirtualWallNoStoppingArea` |
| `/planning/scenario_planning/lane_driving/behavior_planning/behavior_velocity_planner/virtual_wall/speed_bump` | `visualization_msgs/msg/MarkerArray` | [planning_virtual_wall_speed_bump.py](planning_virtual_wall_speed_bump.py) — `PlanningVirtualWallSpeedBump` |
| `/planning/scenario_planning/lane_driving/behavior_planning/behavior_velocity_planner/virtual_wall/stop_line` | `visualization_msgs/msg/MarkerArray` | [planning_virtual_wall_stop_line.py](planning_virtual_wall_stop_line.py) — `PlanningVirtualWallStopLine` |
| `/planning/scenario_planning/lane_driving/behavior_planning/behavior_velocity_planner/virtual_wall/traffic_light` | `visualization_msgs/msg/MarkerArray` | [planning_virtual_wall_traffic_light.py](planning_virtual_wall_traffic_light.py) — `PlanningVirtualWallTrafficLight` |
| `/planning/scenario_planning/lane_driving/motion_planning/motion_velocity_planner/dynamic_obstacle_stop/virtual_walls` | `visualization_msgs/msg/MarkerArray` | [planning_dynamic_obstacle_stop_virtual_walls.py](planning_dynamic_obstacle_stop_virtual_walls.py) — `PlanningDynamicObstacleStopVirtualWalls` |
| `/planning/scenario_planning/lane_driving/motion_planning/motion_velocity_planner/obstacle_velocity_limiter/virtual_walls` | `visualization_msgs/msg/MarkerArray` | [planning_obstacle_velocity_limiter_virtual_walls.py](planning_obstacle_velocity_limiter_virtual_walls.py) — `PlanningObstacleVelocityLimiterVirtualWalls` |
| `/planning/scenario_planning/lane_driving/motion_planning/obstacle_cruise_planner/debug/cruise_planning_info` | `tier4_debug_msgs/msg/Float32MultiArrayStamped` | [planning_debug_cruise_planning_info.py](planning_debug_cruise_planning_info.py) — `PlanningDebugCruisePlanningInfo` |
| `/planning/scenario_planning/lane_driving/motion_planning/obstacle_cruise_planner/debug/marker` | `visualization_msgs/msg/MarkerArray` | [planning_debug_marker.py](planning_debug_marker.py) — `PlanningDebugMarker` |
| `/planning/scenario_planning/lane_driving/motion_planning/obstacle_cruise_planner/virtual_wall/cruise` | `visualization_msgs/msg/MarkerArray` | [planning_virtual_wall_cruise.py](planning_virtual_wall_cruise.py) — `PlanningVirtualWallCruise` |
| `/planning/scenario_planning/lane_driving/motion_planning/obstacle_cruise_planner/virtual_wall/slow_down` | `visualization_msgs/msg/MarkerArray` | [planning_virtual_wall_slow_down.py](planning_virtual_wall_slow_down.py) — `PlanningVirtualWallSlowDown` |
| `/planning/scenario_planning/lane_driving/motion_planning/obstacle_cruise_planner/virtual_wall/stop` | `visualization_msgs/msg/MarkerArray` | [planning_virtual_wall_stop.py](planning_virtual_wall_stop.py) — `PlanningVirtualWallStop` |
| `/planning/scenario_planning/lane_driving/trajectory` | `autoware_planning_msgs/msg/Trajectory` | [planning_lane_driving_trajectory.py](planning_lane_driving_trajectory.py) — `PlanningLaneDrivingTrajectory` |
| `/planning/scenario_planning/max_velocity` | `tier4_planning_msgs/msg/VelocityLimit` | [planning_scenario_planning_max_velocity.py](planning_scenario_planning_max_velocity.py) — `PlanningScenarioPlanningMaxVelocity` |
| `/planning/scenario_planning/scenario_selector/trajectory` | `autoware_planning_msgs/msg/Trajectory` | [planning_scenario_selector_trajectory.py](planning_scenario_selector_trajectory.py) — `PlanningScenarioSelectorTrajectory` |
| `/planning/scenario_planning/trajectory` | `autoware_planning_msgs/msg/Trajectory` | [planning_scenario_planning_trajectory.py](planning_scenario_planning_trajectory.py) — `PlanningScenarioPlanningTrajectory` |
| `/planning/scenario_planning/validator/trajectory` | `autoware_planning_msgs/msg/Trajectory` | [planning_validator_trajectory.py](planning_validator_trajectory.py) — `PlanningValidatorTrajectory` |
| `/planning/scenario_planning/velocity_smoother/trajectory` | `autoware_planning_msgs/msg/Trajectory` | [planning_velocity_smoother_trajectory.py](planning_velocity_smoother_trajectory.py) — `PlanningVelocitySmootherTrajectory` |
| `/planning/steering_factor/static_obstacle_avoidance` | `autoware_adapi_v1_msgs/msg/SteeringFactorArray` | [planning_steering_factor_static_obstacle_avoidance.py](planning_steering_factor_static_obstacle_avoidance.py) — `PlanningSteeringFactorStaticObstacleAvoidance` |
| `/planning/velocity_factors/static_obstacle_avoidance` | `autoware_adapi_v1_msgs/msg/VelocityFactorArray` | [planning_velocity_factors_static_obstacle_avoidance.py](planning_velocity_factors_static_obstacle_avoidance.py) — `PlanningVelocityFactorsStaticObstacleAvoidance` |
| `/sensing/camera/frontcenter/camera_info` | `sensor_msgs/msg/CameraInfo` | [sensing_frontcenter_camera_info.py](sensing_frontcenter_camera_info.py) — `SensingFrontcenterCameraInfo` |
| `/sensing/camera/frontcenter/image_raw` | `sensor_msgs/msg/Image` | [sensing_frontcenter_image_raw.py](sensing_frontcenter_image_raw.py) — `SensingFrontcenterImageRaw` |
| `/sensing/gnss/fixed` | `tier4_debug_msgs/msg/BoolStamped` | [sensing_gnss_fixed.py](sensing_gnss_fixed.py) — `SensingGnssFixed` |
| `/sensing/gnss/pose_with_covariance` | `geometry_msgs/msg/PoseWithCovarianceStamped` | [sensing_gnss_pose_with_covariance.py](sensing_gnss_pose_with_covariance.py) — `SensingGnssPoseWithCovariance` |
| `/sensing/imu/imu_data` | `sensor_msgs/msg/Imu` | [sensing_imu_imu_data.py](sensing_imu_imu_data.py) — `SensingImuImuData` |
| `/sensing/lidar/concatenated/pointcloud` | `sensor_msgs/msg/PointCloud2` | [sensing_concatenated_pointcloud.py](sensing_concatenated_pointcloud.py) — `SensingConcatenatedPointcloud` |
| `/sensing/vehicle_velocity_converter/twist_with_covariance` | `geometry_msgs/msg/TwistWithCovarianceStamped` | [sensing_vehicle_velocity_converter_twist_with_covariance.py](sensing_vehicle_velocity_converter_twist_with_covariance.py) — `SensingVehicleVelocityConverterTwistWithCovariance` |
| `/system/fail_safe/mrm_state` | `autoware_adapi_v1_msgs/msg/MrmState` | [system_fail_safe_mrm_state.py](system_fail_safe_mrm_state.py) — `SystemFailSafeMrmState` |
| `/system/operation_mode/state` | `autoware_adapi_v1_msgs/msg/OperationModeState` | [system_operation_mode_state.py](system_operation_mode_state.py) — `SystemOperationModeState` |
| `/tf` | `tf2_msgs/msg/TFMessage` | [tf.py](tf.py) — `Tf` |
| `/tf_static` | `tf2_msgs/msg/TFMessage` | [tf_static.py](tf_static.py) — `TfStatic` |
| `/vehicle/sensor/fix` | `sensor_msgs/msg/NavSatFix` | [vehicle_sensor_fix.py](vehicle_sensor_fix.py) — `VehicleSensorFix` |
| `/vehicle/sensor/imu1` | `sensor_msgs/msg/Imu` | [vehicle_sensor_imu1.py](vehicle_sensor_imu1.py) — `VehicleSensorImu1` |
| `/vehicle/status/control_mode` | `autoware_vehicle_msgs/msg/ControlModeReport` | [failure_mode.py](failure_mode.py) — `FailureModeDetection` |
| `/vehicle/status/gear_status` | `autoware_vehicle_msgs/msg/GearReport` | [vehicle_status_gear_status.py](vehicle_status_gear_status.py) — `VehicleStatusGearStatus` |
| `/vehicle/status/steering_status` | `autoware_vehicle_msgs/msg/SteeringReport` | [vehicle_status_steering_status.py](vehicle_status_steering_status.py) — `VehicleStatusSteeringStatus` |
| `/vehicle/status/velocity_status` | `autoware_vehicle_msgs/msg/VelocityReport` | [vehicle_status_velocity_status.py](vehicle_status_velocity_status.py) — `VehicleStatusVelocityStatus` |
