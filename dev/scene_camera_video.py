"""Stream front-camera MCAP frames into a sample-time comparison video.

Annotations are display events, not inference calls. The video clock uses MCAP
receipt time, like the existing BagReader. Ground truth and answers are held
until a subsequent event; that hold is a visualization assumption between labels.
"""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from fractions import Fraction
from io import BytesIO
import os
from pathlib import Path
import tempfile

from PIL import Image, ImageDraw, ImageFont, ImageOps

from scenes.extraction.helpers import stamp
from scenes.io.bag_reader import BagReader
from scenes.io.scene_loader import load_scene
from scenes.types import SceneSource, TimeFrame

BLUE = (40, 130, 255)
RED = (255, 70, 70)
UNKNOWN = (180, 180, 180)
WHITE = (245, 245, 245)
GROUND_TRUTH = "ground_truth"
VIDEO_TIME_BASE = Fraction(1, 1_000_000)


def _nanoseconds(value: int | None, field: str) -> int | None:
    """Require exact integer nanoseconds, preserving None as an unknown bound."""
    if value is not None and type(value) is not int:
        raise ValueError(f"{field} must be integer nanoseconds or None")
    return value


@dataclass(frozen=True)
class OverlayEvent:
    """One displayed action becoming available at an exact comparison timestamp.

    Args: timestamp_ns is MCAP-clock ns; track is a model ID or ground_truth;
        action is an action code or None; status distinguishes invalid/missing
        data. sample_id is retained for provenance, not used for scheduling.
    """

    timestamp_ns: int
    track: str
    action: str | None
    status: str = "valid"
    sample_id: str = ""

    def __post_init__(self) -> None:
        """Reject ambiguous time and empty action/track contracts."""
        _nanoseconds(self.timestamp_ns, "timestamp_ns")
        if (
            self.timestamp_ns is None
            or not isinstance(self.track, str)
            or not self.track
        ):
            raise ValueError("Events need an integer timestamp and nonempty track")
        if self.action is not None and (
            not isinstance(self.action, str) or not self.action.strip()
        ):
            raise ValueError("Event action must be a nonempty string or None")
        if not isinstance(self.status, str) or not self.status:
            raise ValueError("Event status must be a nonempty string")


@dataclass(frozen=True)
class OverlayLine:
    """One display line. Args: text is literal text; color is an RGB triplet."""

    text: str
    color: tuple[int, int, int]


@dataclass(frozen=True)
class CameraVideoFrame:
    """One decoded frame. Args: exact receipt/source ns and an RGB Pillow image."""

    received_ns: int
    source_ns: int
    image: Image.Image


class OverlayTimeline:
    """Lookup persistent per-track events without leaking future answers.

    Args: events contains sample-time updates; model_labels preserves display
        order. trigger_ns is the stored trigger activation, not inference time.
    """

    def __init__(
        self,
        events: Iterable[OverlayEvent],
        model_labels: Mapping[str, str],
        trigger_ns: int | None = None,
    ):
        """Index each track once; reject conflicting simultaneous updates."""
        self.trigger_ns = _nanoseconds(trigger_ns, "trigger_ns")
        self.model_labels = dict(model_labels)
        if GROUND_TRUTH in self.model_labels or any(
            not key or not label for key, label in self.model_labels.items()
        ):
            raise ValueError(
                "Model labels need nonempty names and cannot use ground_truth"
            )
        grouped = {track: [] for track in [GROUND_TRUTH, *self.model_labels]}
        for event in events:
            if event.track not in grouped:
                raise ValueError(f"Unknown overlay track: {event.track}")
            # A missing model result does not replace the last available answer.
            if event.track != GROUND_TRUTH and event.status == "missing":
                continue
            grouped[event.track].append(event)
        self.events = {}
        self.times = {}
        for track, values in grouped.items():
            ordered = tuple(sorted(values, key=lambda event: event.timestamp_ns))
            times = tuple(event.timestamp_ns for event in ordered)
            if len(set(times)) != len(times):
                raise ValueError(f"Duplicate overlay timestamp for track {track}")
            self.events[track], self.times[track] = ordered, times

    def _latest(self, track: str, timestamp_ns: int) -> OverlayEvent | None:
        """Find the latest update at or before the current receipt timestamp."""
        index = bisect_right(self.times[track], timestamp_ns) - 1
        return self.events[track][index] if index >= 0 else None

    def lines_at(self, timestamp_ns: int) -> tuple[OverlayLine, ...]:
        """Render labels using CURRENT held GT, so a GT change recolors old answers.

        Unknown references never justify a match/mismatch color. A present invalid
        response is explicit; absent/missing responses keep the earlier answer.
        The introductory Load Models text is a presentation phase only.
        """
        if _nanoseconds(timestamp_ns, "timestamp_ns") is None:
            raise ValueError("timestamp_ns cannot be None")
        truth = self._latest(GROUND_TRUTH, timestamp_ns)
        truth_action = (
            truth.action
            if truth is not None and truth.status in {"valid", "format_wrapped"}
            else None
        )
        predictions = {
            track: self._latest(track, timestamp_ns) for track in self.model_labels
        }
        lines = []
        if self.trigger_ns is None:
            lines.append(OverlayLine("Trigger time unknown", UNKNOWN))
        elif timestamp_ns < self.trigger_ns:
            lines.append(OverlayLine("Waiting for trigger", UNKNOWN))
        else:
            lines.append(OverlayLine("Trigger Activated", BLUE))
        if not any(predictions.values()):
            lines.append(
                OverlayLine(
                    "Load Models",
                    (
                        WHITE
                        if self.trigger_ns is not None
                        and timestamp_ns >= self.trigger_ns
                        else UNKNOWN
                    ),
                )
            )
        for track, label in self.model_labels.items():
            event = predictions[track]
            if event is None:
                lines.append(OverlayLine(f"{label}: NO ANSWER YET", UNKNOWN))
                continue
            action = (
                event.action if event.status in {"valid", "format_wrapped"} else None
            )
            if action is None:
                lines.append(
                    OverlayLine(
                        f"{label}: INVALID OUTPUT",
                        RED if truth_action is not None else UNKNOWN,
                    )
                )
                continue
            color = (
                UNKNOWN
                if truth_action is None
                else (BLUE if action == truth_action else RED)
            )
            suffix = " *" if event.status == "format_wrapped" else ""
            lines.append(OverlayLine(f"{label}: {action}{suffix}", color))
        lines.append(
            OverlayLine(
                f"Ground truth: {truth_action or 'UNKNOWN'}",
                BLUE if truth_action else UNKNOWN,
            )
        )
        return tuple(lines)


def _font(size: int):
    """Choose an installed scalable font, retaining a Pillow-only fallback."""
    candidates = ["/System/Library/Fonts/Supplemental/Arial.ttf", "DejaVuSans.ttf"]
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size=size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def draw_overlay(image: Image.Image, lines: Iterable[OverlayLine]) -> Image.Image:
    """Draw readable colored text on a dark top-right panel, returning an RGB copy.

    Args: image is one camera frame; lines are already colored literal labels.
    Returns: New image with original dimensions. The input image is not mutated.
    """
    output = image.convert("RGB").copy()
    values = tuple(lines)
    if not values:
        return output
    width, height = output.size
    if width < 1 or height < 1:
        raise ValueError("Cannot annotate an empty image")
    margin = max(1, min(width, height) // 50)
    padding = max(2, margin)
    size = max(6, min(28, round(width / 48)))
    drawer = ImageDraw.Draw(output)
    while True:
        font = _font(size)
        boxes = [drawer.textbbox((0, 0), line.text, font=font) for line in values]
        text_width = max(box[2] - box[0] for box in boxes)
        line_height = max(box[3] - min(box[1], 0) for box in boxes) + max(2, size // 5)
        if (
            text_width + 2 * padding <= width - 2 * margin
            and len(values) * line_height + 2 * padding <= height - 2 * margin
        ) or size <= 1:
            break
        size -= 1
    panel_width = min(width - 2 * margin, text_width + 2 * padding)
    panel_height = min(height - 2 * margin, len(values) * line_height + 2 * padding)
    left, top = max(0, width - margin - panel_width), margin
    layer = Image.new("RGBA", output.size)
    layer_drawer = ImageDraw.Draw(layer)
    layer_drawer.rounded_rectangle(
        (left, top, width - margin, top + panel_height),
        radius=max(1, padding),
        fill=(0, 0, 0, 205),
    )
    for index, line in enumerate(values):
        layer_drawer.text(
            (left + padding, top + padding + index * line_height),
            line.text,
            font=font,
            fill=(*line.color, 255),
        )
    return Image.alpha_composite(output.convert("RGBA"), layer).convert("RGB")


def iter_front_camera_frames(
    source: SceneSource,
    topic: str,
    start_ns: int | None = None,
    end_ns: int | None = None,
) -> Iterator[CameraVideoFrame]:
    """Decode EVERY selected compressed camera envelope in receipt order.

    Lower bound is inclusive and explicitly filtered, because BagReader supplies
    pre-window context. End is exclusive. Source time is preserved separately.
    Closing the iterator also closes the underlying reader's file handles.
    """
    timeframe = TimeFrame(start_ns=start_ns, end_ns=end_ns)
    reader = BagReader(source)
    topic_types = reader.topics()
    if topic not in topic_types:
        raise ValueError(f"Front-camera topic absent from scene {source.name}: {topic}")
    if topic_types[topic] not in {
        "sensor_msgs/msg/CompressedImage",
        "sensor_msgs/CompressedImage",
    }:
        raise ValueError(
            f"Expected CompressedImage, got {topic_types[topic]} for {topic}"
        )
    messages = reader.iter_messages((topic,), timeframe)
    try:
        for message in messages:
            if start_ns is not None and message.received_ns < start_ns:
                continue
            if end_ns is not None and message.received_ns >= end_ns:
                break
            payload = bytes(message.data.data)
            with Image.open(BytesIO(payload)) as image:
                rgb = image.convert("RGB")
            yield CameraVideoFrame(
                message.received_ns, stamp(message.data.header.stamp), rgb
            )
    finally:
        close = getattr(messages, "close", None)
        if close is not None:
            close()


def _video_image(
    image: Image.Image, size: tuple[int, int] | None, max_width: int | None
) -> Image.Image:
    """Resize only when explicitly requested; pad to stable even encoder dimensions."""
    if size is None:
        width, height = image.size
        if max_width is not None and width > max_width:
            ratio = max_width / width
            width, height = max_width, max(1, round(height * ratio))
        size = (width + width % 2, height + height % 2)
    if image.size == size:
        return image
    return ImageOps.pad(image, size, method=Image.Resampling.LANCZOS, color=(0, 0, 0))


def write_annotated_video(
    scene_alias: str,
    scenes_file: Path,
    events: Iterable[OverlayEvent],
    model_labels: Mapping[str, str],
    output_path: Path,
    *,
    camera_topic: str,
    trigger_ns: int | None = None,
    start_ns: int | None = None,
    end_ns: int | None = None,
    codec: str = "h264",
    max_width: int | None = None,
) -> dict:
    """Stream all selected MCAP camera frames to a new MP4 comparison video.

    Relative receipt times become variable-rate PTS at microsecond resolution.
    Duplicate/quantized PTS are advanced by one microsecond, retaining every
    frame; their count is returned. Last-frame display duration is encoder-defined,
    not another annotated interval. Nominal 30 fps configures the codec, it does
    not resample or drop frames. All event lookup uses original integer ns.

    Args: scene_alias and scenes_file use the existing scene resolver; events and
        model_labels configure overlays. Bounds select receipt timestamps;
        codec is an available PyAV encoder. max_width optionally bounds resolution.
    Returns: Output path, frame count, time span, dimensions, codec and PTS diagnostics.
    Raises: FileExistsError without overwrite; missing bags, unsupported encoders,
        invalid images or empty intervals fail. Failed temporary outputs are removed.
    """
    import av

    TimeFrame(start_ns=start_ns, end_ns=end_ns)
    if max_width is not None and (type(max_width) is not int or max_width < 2):
        raise ValueError("max_width must be an integer >= 2 or None")
    output = Path(output_path).expanduser().absolute()
    if output.suffix.lower() != ".mp4":
        raise ValueError("output_path must end in .mp4")
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    try:
        encoder = av.codec.Codec(codec, "w")
    except Exception as error:
        raise ValueError(f"Video encoder unavailable: {codec}") from error
    source = load_scene(scene_alias, Path(scenes_file))
    timeline = OverlayTimeline(events, model_labels, trigger_ns)
    frames = iter_front_camera_frames(source, camera_topic, start_ns, end_ns)
    temporary = None
    count, adjustments, previous_pts = 0, 0, -1
    first_ns = last_ns = first_source_ns = last_source_ns = None
    dimensions = None
    try:
        first = next(frames, None)
        if first is None:
            raise ValueError(
                f"No front-camera frames in selected interval for {scene_alias}"
            )
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            dir=output.parent, prefix=f".{output.stem}_", suffix=".mp4", delete=False
        ) as handle:
            temporary = Path(handle.name)
        with av.open(str(temporary), mode="w", format="mp4") as container:
            stream = container.add_stream(codec, rate=30)
            stream.time_base = VIDEO_TIME_BASE
            stream.codec_context.time_base = VIDEO_TIME_BASE
            stream.codec_context.max_b_frames = 0
            stream.pix_fmt = "yuv420p"
            current = first
            while current is not None:
                if first_ns is None:
                    first_ns, first_source_ns = current.received_ns, current.source_ns
                if last_ns is not None and current.received_ns < last_ns:
                    raise ValueError("Camera reader returned decreasing receipt times")
                image = _video_image(current.image, dimensions, max_width)
                if dimensions is None:
                    dimensions = image.size
                    stream.width, stream.height = dimensions
                image = draw_overlay(image, timeline.lines_at(current.received_ns))
                # Subtract epoch integers before rounding to the encoder's time base.
                raw_pts = (current.received_ns - first_ns) // 1000
                pts = max(raw_pts, previous_pts + 1)
                adjustments += pts != raw_pts
                frame = av.VideoFrame.from_image(image)
                frame.pts, frame.time_base = pts, VIDEO_TIME_BASE
                for packet in stream.encode(frame):
                    container.mux(packet)
                count += 1
                previous_pts, last_ns = pts, current.received_ns
                last_source_ns = current.source_ns
                current = next(frames, None)
            for packet in stream.encode():
                container.mux(packet)
        # Publish atomically and exclusively, including concurrent existing targets.
        os.link(temporary, output)
        return {
            "output_path": str(output),
            "scene_alias": scene_alias,
            "n_frames": count,
            "first_received_ns": first_ns,
            "last_received_ns": last_ns,
            "first_source_ns": first_source_ns,
            "last_source_ns": last_source_ns,
            "duration_s": (last_ns - first_ns) / 1e9,
            "source_span_s": (last_ns - first_ns) / 1e9,
            "width": dimensions[0],
            "height": dimensions[1],
            "codec": encoder.name,
            "time_base": str(VIDEO_TIME_BASE),
            "pts_adjustments": adjustments,
            "timing_mode": "sample_time_comparison",
            "clock": "received_ns",
            "start_ns": start_ns,
            "end_ns": end_ns,
        }
    finally:
        close = getattr(frames, "close", None)
        if close is not None:
            close()
        if temporary is not None:
            temporary.unlink(missing_ok=True)
