from data_pipeline.ros import ROS2
from data_pipeline.timeframe import TimeFrame
from data_pipeline.feature_extraction import EXTRACTORS, build_extractors
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import numpy as np
from data_pipeline.feature_extraction.ego import EgoFeatures
from data_pipeline.scene_loader import load_scene, Scene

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


class RecordingTimeExtractor:
    """Use MCAP observation times for a plot without changing source extractors.

    Status messages can repeat a stamp from before the recording began. Both
    topics must use log_time here to compare their observations on the same clock.
    The wrapped extractor retains its original result with source timestamps.
    """

    def __init__(self, extractor):
        self.extractor = extractor
        self.log_times_ns = []

    def process_record(self, message, timestamp_ns):
        self.extractor.process_record(message, timestamp_ns)
        self.log_times_ns.append(timestamp_ns)

    def finalize(self):
        result = self.extractor.finalize()
        timestamps = np.asarray(self.log_times_ns, dtype=np.int64)
        timestamps.setflags(write=False)
        return replace(
            result,
            timestamps_ns=timestamps,
            start_time_ns=int(timestamps[0]) if len(timestamps) else None,
            end_time_ns=int(timestamps[-1]) if len(timestamps) else None,
            timestamp_sources=("log_time",) * len(timestamps),
        )


def load_topics(scene: Scene, start_ns: str, end_ns: str, extractors):

    return ROS2().ros_bag_extract(
        path=scene.paths,
        extractors=extractors,
        start_ns=start_ns,
        end_ns=end_ns,
    )


def load_one_topic_on_inspect(
    scene: Scene, start_ns: str, end_ns: str, topic: str, cnt=1000000
):
    """Inpect topics & message structure
    cnt number of messages are saves to list of samples
    """

    ros2 = ROS2()

    processor = EXTRACTORS[topic]()

    messages = list(
        ros2.ros_bag_inspect(
            path=scene.paths,
            extractors={topic: (topic, processor)},
            cnt=cnt,
            start_ns=start_ns,
            end_ns=end_ns,
        )
    )

    # run through the messages and collect them
    for channel, msg in messages:
        processor.process(msg)

    # print what is the values loaded
    for key, value in processor.get_values().items():
        print(f"{key}: {value}")

    # extract the relevant informations
    return processor.finalize()


def plot_velocity(result: EgoFeatures, path: Path):
    """Plot planar speed in m/s and save an interactive HTML file at path."""
    if len(result.timestamps_ns) == 0:
        raise ValueError("Keine Messwerte zum Plotten vorhanden.")
    if result.longitudinal_velocity is None or result.lateral_velocity is None:
        raise ValueError("Längs- und Quergeschwindigkeit werden benötigt.")

    # Subtract before converting to seconds to preserve timestamp precision.
    time_s = (result.timestamps_ns - result.timestamps_ns[0]) / 1e9
    speed_mps = np.hypot(
        result.longitudinal_velocity.values(),
        result.lateral_velocity.values(),
    )
    fig = px.line(
        x=time_s,
        y=speed_mps,
        labels={
            "x": "Zeit seit erster Messung [s]",
            "y": "Geschwindigkeitsbetrag [m/s]",
        },
        title="Ego-Geschwindigkeit über die Zeit",
        markers=True,
    )
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.write_html(str(path), include_plotlyjs=True)
    fig.show()
    return fig


def check_control_mode(scene, dump_path):
    """Inpect single Topics on Debugging:"""
    # TOPIC = "/localization/kinematic_state"
    #
    # result = load_one_topic_on_inspect(
    #     scene=scene,
    #     timeframe=timeframe,
    #     topic=TOPIC,
    #     cnt=5,
    #     start_ns=timeframe.start,
    #     end_ns=timeframe.end
    # )
    # print()
    # print(result)
    # plot_velocity(result, DUMP_PATH / "velocity.html")

    LOAD_TOPICS = [
        "/vehicle/status/control_mode",
        "/localization/kinematic_state",
        "/edgar/sensor/camera/basler/frontcenter/image_resized_compressed",
        "/vehicle/status/steering_status",
    ]

    llm_topic_extractor = build_extractors(LOAD_TOPICS)

    camera_topic_extractors = {
        camera_topic: (
            camera_topic,
            EXTRACTORS[camera_topic](
                last_n_picture=5, video=False, video_path=dump_path
            ),
        )
        for camera_topic in [
            "/edgar/sensor/camera/basler/frontcenter/image_resized_compressed"
        ]
    }

    results = ROS2().ros_bag_extract(
        path=scene.paths,
        extractors=llm_topic_extractor | camera_topic_extractors,
        start_ns=None,
        end_ns=None,
    )

    kinematic_state = results["/localization/kinematic_state"]
    control_mode = results["/vehicle/status/control_mode"]

    timestamps_ns = np.asarray(kinematic_state.timestamps_ns)
    time_s = (timestamps_ns - timestamps_ns[0]) / 1e9

    speed_mps = np.hypot(
        kinematic_state.longitudinal_velocity.values(),
        kinematic_state.lateral_velocity.values(),
    )

    mode_timestamps_ns = np.asarray(control_mode.timestamps_ns)
    modes = control_mode.modes

    # Control Modes zeitlich sortieren.
    order = np.argsort(mode_timestamps_ns)
    mode_timestamps_ns = mode_timestamps_ns[order]
    modes = modes[order]

    # Für jeden Geschwindigkeitswert den zuletzt gemeldeten Modus finden.
    indices = np.searchsorted(mode_timestamps_ns, timestamps_ns, side="right") - 1

    # Vor der ersten Modusmeldung ist der Modus unbekannt.
    mode_labels = np.full(len(timestamps_ns), "Unbekannt", dtype=object)
    valid = indices >= 0
    mode_labels[valid] = [str(mode) for mode in modes[indices[valid]]]

    fig = px.line(
        x=time_s,
        y=speed_mps,
        labels={"x": "Time [s]", "y": "Speed [m/s]"},
        title="Ego-Geschwindigkeit über die Zeit",
    )
    fig.update_traces(line_color="gray")

    # Strings sorgen für diskrete Farben pro Modus.
    markers = px.scatter(
        x=time_s,
        y=speed_mps,
        color=mode_labels,
        labels={
            "x": "Time [s]",
            "y": "Speed [m/s]",
            "color": "Control Mode",
        },
    )
    fig.add_traces(markers.data)
    fig.update_layout(legend_title_text="Control Mode")

    path = Path(dump_path) / "speed_control_mode.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.write_html(str(path), include_plotlyjs=True)
    fig.show()


def plot_velocity_operation_mode(kinematic_state, operation_mode, path: Path):
    """Plot results from RecordingTimeExtractor on a shared observation timeline."""
    if any(
        source != "log_time"
        for result in (kinematic_state, operation_mode)
        for source in result.timestamp_sources
    ):
        raise ValueError(
            "Für diesen Plot beide Topics mit RecordingTimeExtractor laden."
        )
    timestamps_ns = np.asarray(kinematic_state.timestamps_ns)
    mode_timestamps_ns = np.asarray(operation_mode.timestamps_ns)
    if not len(timestamps_ns) or not len(mode_timestamps_ns):
        raise ValueError(
            "Geschwindigkeits- und Operation-Mode-Messwerte werden benötigt."
        )
    if (
        kinematic_state.longitudinal_velocity is None
        or kinematic_state.lateral_velocity is None
    ):
        raise ValueError("Längs- und Quergeschwindigkeit werden benötigt.")

    speed_order = np.argsort(timestamps_ns, kind="stable")
    mode_order = np.argsort(mode_timestamps_ns, kind="stable")
    timestamps_ns = timestamps_ns[speed_order]
    mode_timestamps_ns = mode_timestamps_ns[mode_order]
    # At duplicate timestamps, use the last recorded state.
    keep = np.r_[mode_timestamps_ns[1:] != mode_timestamps_ns[:-1], True]
    mode_order = mode_order[keep]
    mode_timestamps_ns = mode_timestamps_ns[keep]

    origin_ns = min(timestamps_ns[0], mode_timestamps_ns[0])
    time_s = (timestamps_ns - origin_ns) / 1e9
    mode_time_s = (mode_timestamps_ns - origin_ns) / 1e9
    speed_mps = np.hypot(
        kinematic_state.longitudinal_velocity.values(),
        kinematic_state.lateral_velocity.values(),
    )[speed_order]
    fields = {
        "is_autonomous_mode_available": "Autonomous mode available",
        "is_autoware_control_enabled": "Autoware control enabled",
        "is_in_transition": "Transition in progress",
        "is_local_mode_available": "Local mode available",
        "is_remote_mode_available": "Remote mode available",
        "is_stop_mode_available": "Stop mode available",
        "mode": "Operation mode",
    }
    # Constants from the OperationModeState schema embedded in the recording.
    mode_names = {0: "Unknown", 1: "Stop", 2: "Autonomous", 3: "Local", 4: "Remote"}
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        row_heights=[0.45, 0.55],
        vertical_spacing=0.12,
        subplot_titles=(
            "Ego speed",
            "Operation mode timeline: bars indicate True; colors identify the mode",
        ),
    )
    fig.add_trace(
        go.Scatter(
            x=time_s,
            y=speed_mps,
            mode="lines",
            line=dict(width=2),
            name="Speed",
            hovertemplate="Time: %{x:.3f} s<br>Speed: %{y:.2f} m/s<extra></extra>",
            showlegend=False,
        ),
        row=1,
        col=1,
    )
    colors = px.colors.qualitative.Plotly
    for row_index, field in enumerate(fields):
        values = [operation_mode.records[field][i] for i in mode_order]
        # A state applies until the next change, at most to the last status sample.
        starts = [0] + [i for i in range(1, len(values)) if values[i] != values[i - 1]]
        segments = {}
        for start, stop in zip(starts, starts[1:] + [len(values) - 1]):
            value = values[start]
            if value is None or (field != "mode" and not bool(value)):
                continue
            label = (
                mode_names.get(value, f"Unrecognized ({value})")
                if field == "mode"
                else "True"
            )
            segments.setdefault(label, []).extend(
                [mode_time_s[start], mode_time_s[stop], None]
            )
        for color_index, (label, x_values) in enumerate(segments.items()):
            fig.add_trace(
                go.Scatter(
                    x=x_values,
                    y=[row_index if x is not None else None for x in x_values],
                    mode="lines+markers",
                    line=dict(
                        width=14,
                        color=colors[
                            (color_index if field == "mode" else row_index)
                            % len(colors)
                        ],
                    ),
                    marker=dict(size=5),
                    name=label if field == "mode" else fields[field],
                    showlegend=field == "mode",
                    hovertemplate=(
                        f"{fields[field]}: {label}<br>Time: %{{x:.3f}} s<extra></extra>"
                    ),
                ),
                row=2,
                col=1,
            )

    fig.update_yaxes(title_text="Speed [m/s]", row=1, col=1)
    fig.update_yaxes(
        tickmode="array",
        tickvals=list(range(len(fields))),
        ticktext=list(fields.values()),
        range=[len(fields) - 0.5, -0.5],
        row=2,
        col=1,
    )
    fig.update_xaxes(
        range=[0, max(time_s[-1], mode_time_s[-1])],
        row=2,
        col=1,
    )
    fig.update_xaxes(
        title_text="Time since first recorded message [s]",
        row=2,
        col=1,
    )
    fig.update_layout(
        title="Ego speed and operation mode",
        height=850,
        template="plotly_white",
        margin=dict(l=270),
        legend_title_text="Operation mode",
    )
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.write_html(str(path), include_plotlyjs=True)
    fig.show()
    return fig


def main():

    DUMP_PATH = Path(
        "/Users/jonaskobel/Library/Mobile Documents/com~apple~CloudDocs/TUM /Semesterarbeit/Decision-Making-for-Real-World-Autonomous-Vehicles/dump"
    )

    timeframe = TimeFrame(
        start_ns="2026-06-17 07:47:37.250000279+00:00",
        end_ns="2026-06-17 07:47:40.250000279+00:00",
    )

    scene = load_scene("scene1")

    # check_control_mode(scene, DUMP_PATH)

    CONTROL_AUTHORITY = [
        "/localization/kinematic_state",
        "/control/vehicle_cmd_gate/operation_mode",
        "/control/current_gate_mode",
    ]

    llm_topic_extractor = build_extractors(CONTROL_AUTHORITY)
    llm_topic_extractor = {
        name: (topic, RecordingTimeExtractor(extractor))
        for name, (topic, extractor) in llm_topic_extractor.items()
    }

    results = ROS2().ros_bag_extract(
        path=scene.paths,
        extractors=llm_topic_extractor,
        start_ns=None,
        end_ns=None,
    )

    kinematic_state = results["/localization/kinematic_state"]
    operation_mode = results["/control/vehicle_cmd_gate/operation_mode"]
    current_gate_mode = results["/control/current_gate_mode"]
    plot_velocity_operation_mode(
        kinematic_state, operation_mode, DUMP_PATH / "speed_operation_mode.html"
    )


if __name__ == "__main__":
    main()
