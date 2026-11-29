"""Assemble deterministic samples from confirmed or explicit-time windows."""

from dataclasses import asdict
import hashlib
import json

from ..types import LLMSample, SceneSource, SceneWindow, AnalysisResult
from ..config import PipelineConfig
from .summary import SummaryBuilder
from .plots import ScenePlotter
from .data import build_sample_data
from .context import SampleContextBuilder


class SampleBuilder:
    """Sample assembly.

    Args: config configures export semantics; plots enables interactive figures.
    """

    def __init__(self, config: PipelineConfig, plots: bool = True):
        """Initialize builders. Args: config and plots flag. Returns: None."""
        self.config = config
        self.plots = plots
        self.summary = SummaryBuilder(config)
        self.plotter = ScenePlotter(config)
        self.context = SampleContextBuilder(config)

    def build(
        self,
        source: SceneSource,
        window: SceneWindow,
        analysis: AnalysisResult,
        camera,
        run_metadata: dict,
        *,
        snapshots=(),
        side_cameras=None,
    ) -> LLMSample | None:
        """Prepare one sample.

        Args: source identifies input; window/analysis share a decision time; camera is
            CameraBuffer; run_metadata documents schemas and trigger wiring.
            snapshots are past states; side_cameras supplies optional extra views.
        Returns: LLMSample or None when a required camera frame is unavailable.
        """
        frame = camera.select(window.end_ns)
        if frame is None and self.config.require_camera:
            return None
        summary, mapping = self.summary.build(window, analysis)
        image, camera_status = None, "missing"
        if frame is not None:
            image = camera.decode(frame)
            camera_status = "available"
        settings = asdict(self.config)
        sources = [
            {
                "path": str(path),
                "size_bytes": path.stat().st_size,
                "modified_ns": str(path.stat().st_mtime_ns),
            }
            for path in source.paths
        ]
        event = window.event
        identity = {
            "sources": sources,
            "time": window.end_ns,
            "event": None if event is None else event.key,
            "config": settings,
            "wiring": run_metadata.get("trigger_groups"),
        }
        if event is None:
            identity["sampling_mode"] = "timestamp"
        digest = hashlib.sha256(
            json.dumps(identity, sort_keys=True).encode()
        ).hexdigest()[:16]
        manifest = {
            "sample_id": f"sample_{digest}",
            "schema_version": "1.0",
            "scene_id": source.name,
            "source_recordings": sources,
            "trigger_time_ns": None if event is None else str(window.start_ns),
            "confirmation_time_ns": None if event is None else str(window.end_ns),
            "trigger_group": None if event is None else event.result.name,
            "trigger_anchors": () if event is None else event.result.anchors,
            "trigger_evidence": {} if event is None else event.result.evidence,
            "config": settings,
            "object_id_map": mapping,
            "run": run_metadata,
            "camera": {
                "status": camera_status,
                "topic": camera.topic,
                "source_time_ns": None if frame is None else str(frame.source_ns),
                "received_time_ns": None if frame is None else str(frame.received_ns),
                "age_s": (
                    None if frame is None else (window.end_ns - frame.source_ns) / 1e9
                ),
            },
            "channel_ages_s": {
                name: (window.end_ns - item.received_ns) / 1e9
                for name, item in window.final_state.channels.items()
            },
            "selection_quality": {
                "selection_policy": "relevant_only",
                "excluded_uncertain_count": int(analysis.uncertain.sum()),
                "geometry_available": analysis.context.geometry is not None,
            },
        }
        if analysis.selection:
            manifest["selection_quality"]["object_selection"] = dict(analysis.selection)
        if event is None:
            manifest.update(
                sampling_mode="timestamp",
                requested_time_ns=str(window.end_ns),
                observation_start_ns=str(window.start_ns),
            )
        plots = {}
        if self.plots:
            reverse = {track: short for short, track in mapping.items()}
            plots = {
                mode: self.plotter.plot(window, analysis, mode, reverse)
                for mode in ("all", "relevant")
            }
        extensions = self.context.build(window, analysis, snapshots, mapping)
        views, side_images = {}, {}
        if side_cameras is not None:
            recorded = run_metadata.get("recorded_types")
            views, side_images = side_cameras.select(window.end_ns, recorded)
        extensions["cameras"] = views
        data = build_sample_data(summary, manifest, extensions)
        return LLMSample(
            manifest["sample_id"], data.scene, manifest, image, plots, data, side_images
        )
