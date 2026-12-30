"""Render a loaded full-recording timeline; no IO or trigger evaluation."""

from collections.abc import Sequence
from numbers import Integral
import math

import plotly.graph_objects as go

from .events import format_event_time


def _add_speed_trace(timeline, fig: go.Figure) -> None:
    """Draw a compact speed curve, explicitly breaking measurement/receipt gaps."""
    x, y, details = [], [], []
    previous = None
    max_gap_ns = int(timeline.config.max_age_s * 1e9)
    for time_ns, speed_mps, source_ns in timeline.speed_records:
        if not timeline.start_ns <= time_ns <= timeline.end_ns:
            continue
        if previous is not None:
            last_time, last_source = previous
            receipt_gap = time_ns - last_time > max_gap_ns
            source_gap = (source_ns is not None and last_source is not None
                          and source_ns - last_source > max_gap_ns)
            if receipt_gap or source_gap:
                x.append((time_ns - timeline.recording_start_ns) / 1e9)
                y.append(None)
                details.append(["", "", ""])
        x.append((time_ns - timeline.recording_start_ns) / 1e9)
        y.append(speed_mps)
        details.append([str(time_ns), format_event_time(time_ns),
                        "unknown" if source_ns is None else str(source_ns)])
        previous = (time_ns, source_ns)
    fig.add_trace(go.Scatter(
        x=x, y=y, xaxis="x", yaxis="y2", mode="lines", connectgaps=False,
        name="Ego speed", showlegend=False, line={"color": "#2878b5", "width": 1.3},
        customdata=details,
        hovertemplate=("Ego speed: %{y:.2f} m/s<br>%{customdata[1]}"
                       "<br>Receipt ns: %{customdata[0]}<br>Source ns: %{customdata[2]}<extra></extra>"),
    ))


def plot_timeline(timeline, sample_timestamps_ns: Sequence[int] = (), *, row_height_px: int = 25,
         speed_height_px: int = 60) -> go.Figure:
    """Return a Plotly Figure with red vertical sample markers (no file writes).

    Args: timeline is a loaded RosbagTimelinePlotter; sample_timestamps_ns are
        absolute integer Unix ns, e.g.
        sample.data.scene['decision_time_ns']; floats/seconds are rejected.
        Times outside the displayed window raise ValueError.
    row_height_px controls bar spacing; speed_height_px is 1..75 CSS pixels.
    The speed strip defaults to 60 CSS px, about 1.6 cm at nominal 96 dpi.
    Both panels use the same receipt-time x axis; speed is planar magnitude in m/s.
    Plot time zero is the full recording start; the entire recording is displayed.
    """
    if not timeline.loaded:
        raise RuntimeError("Call load(...) first")
    timestamps = []
    for value in sample_timestamps_ns:
        if isinstance(value, bool) or not isinstance(value, Integral):
            raise TypeError("Sample timestamps must be integer Unix nanoseconds")
        value = int(value)
        if not timeline.start_ns <= value <= timeline.end_ns:
            raise ValueError(f"Sample timestamp outside the displayed time window: {value}")
        timestamps.append(value)
    rows = {"Control source": timeline.control_intervals, **timeline.trigger_intervals}
    fig = go.Figure()
    _add_speed_trace(timeline, fig)
    for label, color in timeline.COLORS.items():
        entries = [(row, a, b) for row, intervals in rows.items() for a, b, state in intervals if state == label]
        if not entries:
            continue
        fig.add_trace(go.Bar(
            name=label, orientation="h", width=0.28, y=[row for row, _, _ in entries],
            base=[(a - timeline.recording_start_ns) / 1e9 for _, a, _ in entries],
            x=[(b - a) / 1e9 for _, a, b in entries], marker_color=color,
            customdata=[[str(a), str(b), format_event_time(a), format_event_time(b)] for _, a, b in entries],
            hovertemplate=("%{y}<br>" + label + "<br>%{customdata[2]} – %{customdata[3]}"
                           "<br>Unix ns: %{customdata[0]} – %{customdata[1]}<extra></extra>"),
        ))
    for i, timestamp in enumerate(sorted(set(timestamps)), 1):
        x = (timestamp - timeline.recording_start_ns) / 1e9
        fig.add_shape(type="line", x0=x, x1=x, y0=0, y1=1, xref="x", yref="paper",
                      line={"color": "red", "width": 2})
        fig.add_annotation(x=x, y=1, yref="paper", text=f"S{i}", showarrow=False,
                           font_color="red", yshift=12)
    if timestamps:
        ordered_samples = sorted(set(timestamps))
        fig.add_trace(go.Scatter(
            x=[(t - timeline.recording_start_ns) / 1e9 for t in ordered_samples],
            y=["Control source"] * len(ordered_samples), mode="markers",
            marker={"color": "red", "symbol": "line-ns", "size": 12, "line_width": 2},
            customdata=[[str(t), format_event_time(t)] for t in ordered_samples],
            hovertemplate="Sample<br>%{customdata[1]}<br>Unix ns: %{customdata[0]}<extra></extra>",
            name="Sample timestamp",
        ))
    fig.update_layout(meta={
        "recording_start_ns": str(timeline.recording_start_ns),
        "recording_end_ns": str(timeline.end_ns), "operation_topic": timeline.operation_topic,
        "scope": "full_recording", "speed_unit": "m/s",
        "sample_timestamps_ns": [str(t) for t in timestamps],
        "trigger_semantics": "raw group TRUE per full track ID",
    })
    _apply_layout(timeline, fig, list(rows), row_height_px=row_height_px, speed_height_px=speed_height_px)
    return fig


def _apply_layout(timeline, fig: go.Figure, rows: Sequence[str], *, row_height_px: int = 25,
                  speed_height_px: int = 60) -> None:
    """Keep a compact plot area with independently positioned header and legend."""
    if isinstance(row_height_px, bool) or not isinstance(row_height_px, Integral) or row_height_px < 1:
        raise ValueError("row_height_px must be a positive integer")
    if isinstance(speed_height_px, bool) or not isinstance(speed_height_px, Integral) or not 1 <= speed_height_px <= 75:
        raise ValueError("speed_height_px must be an integer from 1 to 75 CSS pixels")
    bar_height = int(row_height_px) * max(1, len(rows))
    panel_gap = 14
    plot_height = bar_height + panel_gap + int(speed_height_px)
    speed_bottom = (bar_height + panel_gap) / plot_height
    legend_entries = sum(trace.showlegend is not False for trace in fig.data)
    legend_rows = math.ceil(legend_entries / 3)
    top_margin, bottom_margin = 70, 60 + 20 * legend_rows
    # Paper annotations avoid the native multiline-title clipping at the canvas edge.
    annotations = [a.to_plotly_json() for a in (fig.layout.annotations or ())
                   if a.name not in ("timeline-title", "timeline-recording-start", "timeline-speed-missing")]
    fig.layout.annotations = tuple(annotations)
    fig.update_layout(
        title={"text": None},
        barmode="overlay", template="plotly_white", bargap=0.72,
        height=top_margin + plot_height + bottom_margin,
        margin={"l": 20, "r": 20, "t": top_margin, "b": bottom_margin},
        xaxis={
            "title": {"text": "Time from recording start [s]", "standoff": 8, "font": {"size": 12}},
            "tickfont": {"size": 11},
            "range": [(timeline.start_ns - timeline.recording_start_ns) / 1e9,
                      (timeline.end_ns - timeline.recording_start_ns) / 1e9],
        },
        yaxis={
            "categoryorder": "array", "categoryarray": list(rows), "autorange": "reversed",
            "tickvals": list(rows), "tickfont": {"size": 11}, "automargin": True,
            "domain": [0, bar_height / plot_height],
            "ticktext": [row if " · " not in row else row.split(" · ", 1)[0] + f" · Vehicle {i}"
                         for i, row in enumerate(rows)],
        },
        yaxis2={
            "domain": [speed_bottom, 1], "anchor": "x", "type": "linear",
            "title": {"text": "v [m/s]", "standoff": 4, "font": {"size": 10}},
            "tickfont": {"size": 9}, "nticks": 3, "rangemode": "tozero",
            "showgrid": True, "gridcolor": "#eeeeee", "zeroline": False, "automargin": True,
        },
        legend={"orientation": "h", "x": 0, "xanchor": "left",
                "y": -50 / plot_height, "yanchor": "top", "font": {"size": 11},
                "entrywidth": 0.32, "entrywidthmode": "fraction"},
    )
    fig.add_annotation(
        name="timeline-title", x=0, y=1, xref="paper", yref="paper",
        xanchor="left", yanchor="bottom", yshift=43, showarrow=False,
        text=f"{timeline.source.name}: Control source and trigger vehicles", font={"size": 14},
    )
    fig.add_annotation(
        name="timeline-recording-start", x=0, y=1, xref="paper", yref="paper",
        xanchor="left", yanchor="bottom", yshift=25, showarrow=False,
        text="Recording start: " + format_event_time(timeline.recording_start_ns) + " (Europe/Berlin)",
        font={"size": 10},
    )
    if not any(trace.yaxis == "y2" and any(value is not None for value in trace.y)
               for trace in fig.data if trace.type == "scatter"):
        fig.add_annotation(
            name="timeline-speed-missing", x=0.5, y=(speed_bottom + 1) / 2,
            xref="paper", yref="paper", text="No ego speed data", showarrow=False,
            font={"size": 10, "color": "#777777"},
        )


