from data_pipeline.ros import ROS2
from data_pipeline.timeframe import TimeFrame
from data_pipeline.feature_extraction import EXTRACTORS, build_extractors
from contextlib import ExitStack
from dataclasses import replace
from html import escape
from pathlib import Path
from textwrap import wrap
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

    Status messages can repeat a stamp from before the recording began. All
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


def plot_velocity_operation_mode(
    kinematic_state, operation_mode, current_gate_mode, diagnostic, path: Path
):
    """Plot results from RecordingTimeExtractor on a shared observation timeline."""
    if any(
        source != "log_time"
        for result in (kinematic_state, operation_mode, current_gate_mode, diagnostic)
        for source in result.timestamp_sources
    ):
        raise ValueError(
            "Load all four topics with RecordingTimeExtractor for this plot."
        )
    timestamps_ns = np.asarray(kinematic_state.timestamps_ns)
    mode_timestamps_ns = np.asarray(operation_mode.timestamps_ns)
    gate_timestamps_ns = np.asarray(current_gate_mode.timestamps_ns)
    diagnostic_timestamps_ns = np.asarray(diagnostic.timestamps_ns)
    if any(
        not len(times)
        for times in (
            timestamps_ns,
            mode_timestamps_ns,
            gate_timestamps_ns,
            diagnostic_timestamps_ns,
        )
    ):
        raise ValueError(
            "Speed, operation mode, current gate mode and diagnostic samples are required."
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

    gate_order = np.argsort(gate_timestamps_ns, kind="stable")
    gate_timestamps_ns = gate_timestamps_ns[gate_order]
    keep = np.r_[gate_timestamps_ns[1:] != gate_timestamps_ns[:-1], True]
    gate_order = gate_order[keep]
    gate_timestamps_ns = gate_timestamps_ns[keep]

    diagnostic_order = np.argsort(diagnostic_timestamps_ns, kind="stable")
    # Keep every message for hover labels, even when timestamps or levels repeat.
    diagnostic_message_order = diagnostic_order.copy()
    diagnostic_timestamps_ns = diagnostic_timestamps_ns[diagnostic_order]
    keep = np.r_[diagnostic_timestamps_ns[1:] != diagnostic_timestamps_ns[:-1], True]
    diagnostic_order = diagnostic_order[keep]
    diagnostic_timestamps_ns = diagnostic_timestamps_ns[keep]

    origin_ns = min(
        timestamps_ns[0],
        mode_timestamps_ns[0],
        gate_timestamps_ns[0],
        diagnostic_timestamps_ns[0],
    )
    time_s = (timestamps_ns - origin_ns) / 1e9
    mode_time_s = (mode_timestamps_ns - origin_ns) / 1e9
    gate_time_s = (gate_timestamps_ns - origin_ns) / 1e9
    diagnostic_time_s = (diagnostic_timestamps_ns - origin_ns) / 1e9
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
    # GateMode defines only AUTO and EXTERNAL; retain any unexpected values too.
    gate_names = {0: "Auto", 1: "External"}
    gate_colors = {"Auto": "#008B8B", "External": "#7B3294"}
    diagnostic_names = {0: "OK", 1: "WARN", 2: "ERROR", 3: "STALE", None: "None"}
    # Dedicated diagnostic palette; colors do not depend on encounter order.
    diagnostic_colors = {
        "OK": "#2E7D32",
        "WARN": "#F59E0B",
        "ERROR": "#D32F2F",
        "STALE": "#EC4899",
        "None": "#2563EB",
    }
    timeline_rows = [
        (
            label,
            mode_time_s,
            [operation_mode.records[field][i] for i in mode_order],
            mode_names if field == "mode" else None,
            None,
        )
        for field, label in fields.items()
    ]
    timeline_rows.append(
        (
            "Current gate mode",
            gate_time_s,
            [current_gate_mode.data[i] for i in gate_order],
            gate_names,
            gate_colors,
        )
    )
    timeline_rows.append(
        (
            "Diagnostics: maximum reported level",
            diagnostic_time_s,
            [diagnostic.max_reported_level[i] for i in diagnostic_order],
            diagnostic_names,
            diagnostic_colors,
        )
    )
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        row_heights=[0.45, 0.55],
        vertical_spacing=0.12,
        subplot_titles=(
            "Ego speed",
            "Status timelines: bars indicate True; colors identify modes and diagnostic levels",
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
    for row_index, (
        row_label,
        status_time_s,
        values,
        state_names,
        state_colors,
    ) in enumerate(timeline_rows):
        # A state applies until the next change, at most to the last status sample.
        starts = [0] + [i for i in range(1, len(values)) if values[i] != values[i - 1]]
        segments = {}
        for start, stop in zip(starts, starts[1:] + [len(values) - 1]):
            value = values[start]
            if state_names is None and not bool(value):
                continue
            if value is None and None not in state_names:
                continue
            label = (
                state_names.get(value, f"Unrecognized ({value})")
                if state_names is not None
                else "True"
            )
            segments.setdefault(label, []).extend(
                [status_time_s[start], status_time_s[stop], None]
            )
        for color_index, (label, x_values) in enumerate(segments.items()):
            color = (
                state_colors.get(label, "#6B7280")
                if state_colors is not None
                else colors[
                    (color_index if state_names is not None else row_index)
                    % len(colors)
                ]
            )
            fig.add_trace(
                go.Scatter(
                    x=x_values,
                    y=[row_index if x is not None else None for x in x_values],
                    mode="lines+markers",
                    line=dict(
                        width=14,
                        color=color,
                    ),
                    marker=dict(size=5, color=color),
                    name=label if state_names is not None else row_label,
                    showlegend=state_names is not None,
                    legendgroup=row_label,
                    legendgrouptitle_text=(
                        row_label if state_names is not None else None
                    ),
                    # Diagnostic details are attached to individual messages below,
                    # not the endpoints of merged intervals. OK has no hover label.
                    hoverinfo="skip" if state_colors is diagnostic_colors else None,
                    hovertemplate=(
                        None
                        if state_colors is diagnostic_colors
                        else f"{row_label}: {label}<br>Time: %{{x:.3f}} s<extra></extra>"
                    ),
                ),
                row=2,
                col=1,
            )

    # A severity can remain unchanged while its messages change. Place hover
    # targets at every WARN/ERROR/STALE message instead of only at level changes.
    diagnostic_events = {}
    for index in diagnostic_message_order:
        level = diagnostic.max_reported_level[index]
        if level not in (1, 2, 3):
            continue
        details = []
        for status in diagnostic.statuses[index]:
            if status["level"] not in (1, 2, 3):
                continue
            message = "<br>".join(
                escape(line) for line in wrap(str(status["message"]), width=90)
            )
            details.append(
                f"<b>{diagnostic_names[status['level']]}: "
                f"{escape(str(status['name']))}</b><br>{message}"
            )
        timestamp_ns = int(diagnostic.timestamps_ns[index])
        event = diagnostic_events.setdefault(
            timestamp_ns, {"level": level, "details": []}
        )
        event["level"] = level
        # Messages at identical timestamps share a tooltip so none is obscured.
        event["details"].append("<br><br>".join(details))

    for level in (1, 2, 3):
        events = [
            (timestamp, event)
            for timestamp, event in diagnostic_events.items()
            if event["level"] == level
        ]
        if not events:
            continue
        label = diagnostic_names[level]
        fig.add_trace(
            go.Scatter(
                x=[(timestamp - int(origin_ns)) / 1e9 for timestamp, _ in events],
                y=[len(timeline_rows) - 1] * len(events),
                mode="markers",
                marker=dict(size=8, color=diagnostic_colors[label]),
                name=label,
                showlegend=False,
                legendgroup="Diagnostics: maximum reported level",
                customdata=["<br><br>".join(event["details"]) for _, event in events],
                hovertemplate=("Time: %{x:.3f} s<br><br>%{customdata}<extra></extra>"),
                hoverlabel=dict(align="left"),
            ),
            row=2,
            col=1,
        )

    fig.update_yaxes(title_text="Speed [m/s]", row=1, col=1)
    fig.update_yaxes(
        tickmode="array",
        tickvals=list(range(len(timeline_rows))),
        ticktext=[row[0] for row in timeline_rows],
        range=[len(timeline_rows) - 0.5, -0.5],
        row=2,
        col=1,
    )
    fig.update_xaxes(
        range=[
            0,
            max(time_s[-1], mode_time_s[-1], gate_time_s[-1], diagnostic_time_s[-1]),
        ],
        row=2,
        col=1,
    )
    fig.update_xaxes(
        title_text="Time since first recorded message [s]",
        row=2,
        col=1,
    )
    fig.update_layout(
        title="Ego speed, operation mode, gate mode and diagnostics",
        height=950,
        template="plotly_white",
        margin=dict(l=270),
        legend_title_text="",
    )
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.write_html(str(path), include_plotlyjs=True)
    fig.show()
    return fig


def main():

    DUMP_PATH = Path(
        "/Users/jonaskobel/Library/Mobile Documents/com~apple~CloudDocs/TUM /Semesterarbeit/Decision-Making-for-Real-World-Autonomous-Vehicles/analysis/scene2"
    )

    timeframe = TimeFrame(
        start_ns="2026-06-17 07:47:37.250000279+00:00",
        end_ns="2026-06-17 07:47:40.250000279+00:00",
    )

    scene = load_scene("scene2")

    # check_control_mode(scene, DUMP_PATH)

    CONTROL_AUTHORITY = [
        "/localization/kinematic_state",
        "/control/vehicle_cmd_gate/operation_mode",
        "/control/current_gate_mode",
        "/diagnostics",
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
    diagnostic = results["/diagnostics"]

    plot_velocity_operation_mode(
        kinematic_state,
        operation_mode,
        current_gate_mode,
        diagnostic,
        DUMP_PATH / "speed_operation_mode.html",
    )


if __name__ == "__main__":
    main()
