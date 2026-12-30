"""Interactive, resumable manual action labels for exported scene samples.

Only an explicit save writes sample-local ground_truth.yaml. Existing run
snapshots, camera images, scene JSON and plot HTML are never changed.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timezone
from html import escape
import json
import os
from pathlib import Path
import re
import tempfile
from uuid import uuid4

import yaml

from llm_pipeline_old.prompting.loaders import ActionSetLoader
from llm_pipeline_old.sample_loader import discover_samples
from llm_pipeline_old.types import PreparedPrompt
from llm_pipeline_old.validation import (
    annotation_draft,
    ground_truth_status,
    load_ground_truth,
)

ACTION_CODES = {
    1: "WAIT",
    2: "CONTINUE_ROUTE",
    3: "CONSIDER_PASSING_LEFT",
    4: "CONSIDER_PASSING_RIGHT",
    5: "STOP",
}
AUTO_DESCRIPTION = "Manuelle Referenzaktion zum angezeigten Entscheidungszeitpunkt: "


@dataclass(frozen=True)
class LabelSample:
    """One exported sample; decision_time_ns is an exact absolute timestamp."""

    directory: Path
    sample_id: str
    scene_id: str
    decision_time_ns: int


def _natural_key(value: str) -> tuple:
    """Sort scene names numerically, e.g. scene2 before scene10."""
    return tuple(
        (0, int(part)) if part.isdigit() else (1, part.casefold())
        for part in re.split(r"(\d+)", value)
    )


def _index_sample(directory: Path) -> LabelSample:
    """Read minimal identity and time metadata without loading images or models."""
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    scene = json.loads((directory / "scene.json").read_text(encoding="utf-8"))
    for name in ("sample_id", "scene_id"):
        if not isinstance(manifest.get(name), str) or not manifest[name].strip():
            raise ValueError(f"Ungültiges {name}: {directory}")
    raw_time = scene.get("decision_time_ns")
    if isinstance(raw_time, bool) or not re.fullmatch(r"[0-9]+", str(raw_time)):
        raise ValueError(f"Ungültiger ganzzahliger decision_time_ns: {directory}")
    return LabelSample(
        directory, manifest["sample_id"], manifest["scene_id"], int(raw_time)
    )


def timestamp_utc(timestamp_ns: int) -> str:
    """Format absolute nanoseconds as UTC without rounding through float seconds."""
    seconds, nanoseconds = divmod(timestamp_ns, 1_000_000_000)
    date = datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    return f"{date}.{nanoseconds:09d} UTC"


class LabelingSession:
    """Order a dataset once and save human-selected actions with history and resume.

    Args: dataset_root contains completed exports; action_file selects the
        existing action-only contract. Construction is read-only.
    """

    def __init__(self, dataset_root: Path, action_file: Path):
        self.dataset_root = Path(dataset_root).expanduser().resolve()
        action_file = Path(action_file).expanduser().resolve()
        actions = ActionSetLoader(action_file.parent).load(action_file.stem)
        self.action_set = actions.reference
        self.response_schema = actions.document["response_schema"]
        if (
            set(self.response_schema["required"]) != {"action"}
            or set(self.response_schema["properties"]) != {"action"}
            or set(self.response_schema["properties"]["action"]["enum"])
            != set(ACTION_CODES.values())
        ):
            raise ValueError(
                "Die Labelansicht benötigt einen Vertrag mit genau diesen fünf Aktionen."
            )
        samples = [
            _index_sample(path) for path in discover_samples([self.dataset_root])
        ]
        self.samples = tuple(
            sorted(
                samples,
                key=lambda sample: (
                    _natural_key(sample.scene_id),
                    _natural_key(
                        str(sample.directory.parent.relative_to(self.dataset_root))
                    ),
                    sample.decision_time_ns,
                    sample.sample_id,
                ),
            )
        )
        self.index = 0
        self._snapshot: bytes | None = None
        self.first_unlabeled()

    @property
    def current(self) -> LabelSample | None:
        """Return the current sample, or None at the end of the traversal."""
        return self.samples[self.index] if self.index < len(self.samples) else None

    def _prompt(self, sample: LabelSample) -> PreparedPrompt:
        """Bind the existing ground-truth validator to one sample and action set."""
        return PreparedPrompt(
            sample.sample_id,
            "manual_labeling",
            "",
            None,
            self.response_schema,
            {"action_set": self.action_set},
        )

    def read_annotation(self, sample: LabelSample) -> dict | None:
        """Read existing truth without changing the snapshot captured on navigation."""
        return load_ground_truth(sample.directory / "ground_truth.yaml")

    def is_complete(self, sample: LabelSample) -> bool:
        """Count only identity-compatible, schema-valid complete references."""
        status, _ = ground_truth_status(
            self.read_annotation(sample), self._prompt(sample)
        )
        return status == "complete"

    @property
    def completed_count(self) -> int:
        """Count validated sample-local labels, including labels from earlier sessions."""
        return sum(self.is_complete(sample) for sample in self.samples)

    def _capture_snapshot(self) -> None:
        """Remember the exact truth bytes displayed at this navigation position."""
        path = self.current.directory / "ground_truth.yaml" if self.current else None
        self._snapshot = path.read_bytes() if path and path.exists() else None

    def move(self, offset: int) -> None:
        """Navigate without saving, including an end position after the last sample."""
        self.index = max(0, min(len(self.samples), self.index + offset))
        self._capture_snapshot()

    def first_unlabeled(self) -> None:
        """Resume at the first sample without a valid complete annotation."""
        self.index = next(
            (
                i
                for i, sample in enumerate(self.samples)
                if not self.is_complete(sample)
            ),
            len(self.samples),
        )
        self._capture_snapshot()

    def save(self, code: int | str, description: str = "") -> Path:
        """Validate and atomically save the current action, then advance one sample.

        Existing YAML metadata is preserved and its exact bytes are backed up in
        ground_truth_history. A concurrent edit, incompatible annotation, invalid
        code, or write error raises without advancing. A blank description uses
        an explicitly identified action annotation, never an inferred scene cause.
        """
        normalized = str(code).strip()
        if normalized not in {str(number) for number in ACTION_CODES}:
            raise ValueError("Action-Code muss 1, 2, 3, 4 oder 5 sein.")
        sample = self.current
        if sample is None:
            raise ValueError("Ende erreicht. Zuerst ein Sample auswählen.")
        path = sample.directory / "ground_truth.yaml"
        previous = path.read_bytes() if path.exists() else None
        if previous != self._snapshot:
            raise ValueError(
                f"Ground truth wurde zwischenzeitlich geändert. Neu auswählen: {path}"
            )
        document = self.read_annotation(sample)
        if document is None:
            document = annotation_draft(
                sample.sample_id, self.action_set, self.response_schema
            )
        if (
            document.get("sample_id") != sample.sample_id
            or document.get("action_set") != self.action_set
            or document.get("schema_version") != "1.0"
        ):
            raise ValueError(f"Inkompatible vorhandene Ground Truth: {path}")
        document = deepcopy(document)
        action = ACTION_CODES[int(normalized)]
        existing_description = document.get("description", "")
        if not description.strip() and isinstance(existing_description, str):
            if not existing_description.startswith(AUTO_DESCRIPTION):
                description = existing_description
        document["description"] = description.strip() or f"{AUTO_DESCRIPTION}{action}."
        expected = document.setdefault("expected", {})
        if not isinstance(expected, dict):
            raise ValueError(f"expected muss ein Mapping sein: {path}")
        expected["action"] = action
        document["status"] = "complete"
        status, errors = ground_truth_status(document, self._prompt(sample))
        if status != "complete":
            raise ValueError(f"Ungültige Ground Truth: {path}: {errors}")
        content = yaml.safe_dump(document, sort_keys=False, allow_unicode=True)
        self._write_annotation(path, content, previous)
        self.move(1)
        return path

    def _write_annotation(
        self, path: Path, content: str, previous: bytes | None
    ) -> None:
        """Back up exact old bytes and replace via a flushed sibling temporary file."""
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=path.parent,
                prefix=".ground_truth_",
                suffix=".tmp",
                delete=False,
            ) as stream:
                temporary = Path(stream.name)
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            if (path.read_bytes() if path.exists() else None) != previous:
                raise ValueError(
                    f"Ground truth wurde während des Speicherns geändert: {path}"
                )
            if previous is not None:
                history = path.parent / "ground_truth_history"
                history.mkdir(exist_ok=True)
                stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
                with (history / f"{stamp}_{uuid4().hex[:8]}.yaml").open("xb") as backup:
                    backup.write(previous)
            os.replace(temporary, path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)


class NotebookLabeler:
    """Notebook widgets showing just the current sample and explicit save actions.

    Requires ipywidgets and IPython in the selected notebook kernel. Plots are
    embedded from existing standalone HTML and work without a CDN or web server.
    """

    def __init__(self, session: LabelingSession):
        import ipywidgets as widgets

        self.session = session
        self.header = widgets.HTML()
        self.message = widgets.HTML()
        self.camera = widgets.Image(
            format="jpg",
            layout=widgets.Layout(
                max_height="350px", max_width="100%", object_fit="contain"
            ),
        )
        self.camera_note = widgets.HTML()
        self.plots = [widgets.HTML(), widgets.HTML()]
        self.code = widgets.Text(
            placeholder="1–5 eingeben, dann Enter", description="Action-Code:"
        )
        self.description = widgets.Textarea(
            placeholder="Optional: eigene Situationsbeschreibung",
            description="Notiz:",
            layout=widgets.Layout(width="100%"),
        )
        # on_submit handles Enter explicitly; losing focus must never save a label.
        self.code.on_submit(self._save)
        save = widgets.Button(description="Speichern + weiter", button_style="success")
        save.on_click(self._save)
        self.action_row = widgets.HBox(layout=widgets.Layout(flex_flow="row wrap"))
        previous = widgets.Button(description="← Zurück")
        previous.on_click(lambda _: self._navigate(-1))
        skip = widgets.Button(
            description="Weiter ohne Speichern →", layout=widgets.Layout(width="auto")
        )
        skip.on_click(lambda _: self._navigate(1))
        resume = widgets.Button(
            description="Erstes offenes Sample", layout=widgets.Layout(width="auto")
        )
        resume.on_click(lambda _: self._resume())
        self.controls = [self.code, self.description, save]
        visuals = widgets.GridBox(
            [widgets.VBox([self.camera_note, self.camera]), *self.plots],
            layout=widgets.Layout(
                grid_template_columns="repeat(auto-fit, minmax(280px, 1fr))",
                grid_gap="12px",
                width="100%",
            ),
        )
        self.widget = widgets.VBox(
            [
                self.header,
                self.action_row,
                widgets.HBox([self.code, save]),
                self.message,
                visuals,
                self.description,
                widgets.HBox([previous, skip, resume]),
            ]
        )
        self._view_sample = None
        self.render()

    def _save(self, _) -> None:
        """Save only on Enter or an explicit save button."""
        self._save_code(self.code.value)

    def _save_code(
        self, code: int | str, expected_sample: LabelSample | None = None
    ) -> None:
        """Preserve the current view and error on failure; advance after durable save."""
        if self._view_sample != self.session.current or self._view_sample is None:
            self.message.value = (
                "<p>Die Sampleansicht ist nicht vollständig geladen.</p>"
            )
            return
        if expected_sample is not None and expected_sample != self.session.current:
            return  # A queued double-click must not label the next, unseen sample.
        try:
            path = self.session.save(code, self.description.value)
        except (OSError, ValueError, yaml.YAMLError) as error:
            self.message.value = (
                f'<p style="color:#b00020">Nicht gespeichert: {escape(str(error))}</p>'
            )
            return
        self.render()
        self.message.value = (
            f'<p style="color:#187034">Gespeichert: {escape(str(path))}</p>'
            + self.message.value
        )

    def _navigate(self, offset: int) -> None:
        """Discard unsaved form input and navigate without writing any annotation."""
        self.session.move(offset)
        self.render()

    def _resume(self) -> None:
        """Return to the first remaining sample, including previously skipped items."""
        self.session.first_unlabeled()
        self.render()

    def render(self) -> None:
        """Clear stale media and enable saving only after all current media loaded."""
        self._view_sample = None
        for control in [*self.controls, *self.action_row.children]:
            control.disabled = True
        for button in self.action_row.children:
            button.close()
        self.action_row.children = ()
        self.header.value = "<p>Sample wird geladen …</p>"
        self.camera.value = b""
        self.camera_note.value = ""
        for plot in self.plots:
            plot.value = ""
        self.message.value = ""
        try:
            self._render_content()
        except (OSError, ValueError, yaml.YAMLError) as error:
            sample = self.session.current
            path = sample.directory if sample else self.session.dataset_root
            self.message.value = (
                f'<p style="color:#b00020">Ansicht nicht vollständig geladen: '
                f"{escape(str(path))}: {escape(str(error))}. "
                "Speichern ist gesperrt. Navigation bleibt möglich.</p>"
            )
            return
        if self.session.current is not None:
            self._view_sample = self.session.current
            for control in [*self.controls, *self.action_row.children]:
                control.disabled = False

    def _render_content(self) -> None:
        """Populate one view; the public render method keeps saving locked on error."""
        import ipywidgets as widgets

        sample = self.session.current
        buttons = []
        if sample is not None:
            for number, action in ACTION_CODES.items():
                button = widgets.Button(
                    description=f"{number}: {action}",
                    disabled=True,
                    layout=widgets.Layout(width="auto"),
                )
                button.on_click(
                    lambda _, number=number, sample=sample: self._save_code(
                        number, sample
                    )
                )
                buttons.append(button)
        old_buttons = self.action_row.children
        self.action_row.children = tuple(buttons)
        for button in old_buttons:
            button.close()
        complete = self.session.completed_count
        self.code.value = ""
        self.description.value = ""
        self.message.value = ""
        if sample is None:
            self.header.value = (
                f"<h3>Ende erreicht · {complete}/{len(self.session.samples)} gelabelt</h3>"
                "<p>Offene/übersprungene Samples: „Erstes offenes Sample“ anklicken. "
                "Mit „Zurück“ können vorhandene Labels korrigiert werden.</p>"
            )
            self.camera.value = b""
            self.camera_note.value = ""
            for plot in self.plots:
                plot.value = ""
            return
        group = [
            item
            for item in self.session.samples
            if item.scene_id == sample.scene_id
            and item.directory.parent == sample.directory.parent
        ]
        elapsed_s = (sample.decision_time_ns - group[0].decision_time_ns) / 1e9
        annotation = self.session.read_annotation(sample)
        expected = annotation.get("expected") if annotation else None
        current_action = expected.get("action") if isinstance(expected, dict) else None
        if annotation:
            text = annotation.get("description") or ""
            self.description.value = "" if text.startswith(AUTO_DESCRIPTION) else text
        self.header.value = (
            f"<h3>{escape(sample.scene_id)} · Sample {group.index(sample) + 1}/{len(group)} "
            f"· Gesamt {self.session.index + 1}/{len(self.session.samples)} "
            f"· Gelabelt {complete}</h3>"
            f"<p><b>{escape(timestamp_utc(sample.decision_time_ns))}</b><br>"
            f"decision_time_ns: <code>{sample.decision_time_ns}</code> "
            f"· +{elapsed_s:.3f} s seit erstem Sample dieses Szenenexports<br>"
            f"Vorhandene Aktion: <b>{escape(str(current_action or 'offen'))}</b> "
            f"· Action-Set: {escape(self.session.action_set)}<br>"
            f"<small>{escape(str(sample.directory))}</small></p>"
        )
        image = sample.directory / "camera.jpg"
        self.camera.value = image.read_bytes() if image.is_file() else b""
        self.camera_note.value = (
            "<b>Kamerabild</b>" if image.is_file() else "<b>Kamerabild fehlt.</b>"
        )
        panels = []
        for name in ("scene_relevant.html", "scene_all.html"):
            path = sample.directory / name
            if path.is_file():
                html = escape(path.read_text(encoding="utf-8"), quote=True)
                panel = (
                    f'<iframe title="{name}" sandbox="allow-scripts" srcdoc="{html}" '
                    'style="width:100%;height:480px;border:1px solid #ddd"></iframe>'
                )
            else:
                panel = "<p>Plotdatei fehlt.</p>"
            panels.append(f"<section><b>{name}</b>{panel}</section>")
        for plot, panel in zip(self.plots, panels):
            plot.value = panel

    def show(self) -> None:
        """Display one persistent view; callbacks replace its current sample content."""
        from IPython.display import display

        display(self.widget)
