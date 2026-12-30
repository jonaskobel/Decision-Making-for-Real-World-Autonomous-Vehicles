"""Package scene facts and optional experiments into a self-contained text review."""

import json
import os
from pathlib import Path
import re
from urllib.parse import quote

from .prompting.formatting import json_text
from .sample_loader import SampleLoader


def fenced(text: str, language: str = "") -> str:
    """Protect embedded prompts/outputs from breaking Markdown.

    Args: text is arbitrary artifact text; language optionally labels the code block.
    Returns: A fenced block longer than any backtick run in the content.
    """
    length = max([3] + [len(item) + 1 for item in re.findall(r"`+", text)])
    fence = "`" * length
    return f"{fence}{language}\n{text}\n{fence}"


def file_link(path: Path, directory: Path) -> str:
    """Build a portable Markdown target.

    Args: path is an artifact; directory contains the report.
    Returns: URL-escaped relative link.
    """
    return quote(os.path.relpath(path, directory))


def prompt_review(directory: Path) -> str:
    """Include exact text, versioned resources and selected Python template.

    Args: directory is one prompts/variant folder.
    Returns: Markdown showing all inputs needed to interpret the experiment.
    """
    provenance = json.loads((directory / "provenance.json").read_text(encoding="utf-8"))
    source = provenance["template_sources"]["selected_template.py"]
    return "\n\n".join(
        (
            f"## Promptvariante: {directory.name}",
            fenced((directory / "prompt.txt").read_text(encoding="utf-8"), "text"),
            "### System-Prompt",
            fenced(provenance["system_text"], "text"),
            "### Aktionsset",
            fenced(json_text(provenance["action_document"]), "json"),
            "### Python-Template",
            fenced(source, "python"),
            "### Herkunft",
            fenced(
                json_text(
                    {
                        key: value
                        for key, value in provenance.items()
                        if key.endswith("sha256")
                        or key
                        in ("template", "system_prompt", "action_set", "include_image")
                    }
                ),
                "json",
            ),
        )
    )


def result_review(path: Path, validation_root: Path | None) -> str:
    """Show raw response and the available side-by-side comparison.

    Args: path is result.json; validation_root optionally selects a later annotation pass.
    Returns: Markdown without interpreting correctness.
    """
    document = json.loads(path.read_text(encoding="utf-8"))
    comparison = path.with_name("validation.json")
    if validation_root is not None:
        comparison = (
            validation_root
            / "models"
            / path.parent.parent.name
            / path.parent.name
            / "validation.json"
        )
    validation = "Keine Validierung vorhanden."
    if comparison.exists():
        validation = fenced(comparison.read_text(encoding="utf-8"), "json")
    return "\n\n".join(
        (
            f"## Modell: {path.parent.parent.name} / Variante: {path.parent.name}",
            fenced(json_text(document), "json"),
            "### Gegenüberstellung",
            validation,
        )
    )


class ReviewExporter:
    """Create review documents for samples with or without model results."""

    def export(
        self,
        directory: Path,
        output: Path | None = None,
        validation_root: Path | None = None,
    ) -> Path:
        """Assemble facts, image links, prompts, answers and manual comparisons.

        Args: directory is a sample or prepared run; output is a new Markdown path;
            validation_root optionally selects a later saved validation.
        Returns: Created report path. Existing reports are not overwritten.
        """
        directory = Path(directory).resolve()
        output = Path(output).resolve() if output else directory / "review.md"
        is_run = (directory / "prepared.json").exists()
        if is_run:
            data = json.loads(
                (directory / "sample_data.json").read_text(encoding="utf-8")
            )
            sample_dir = directory.parent.parent
        else:
            data = SampleLoader().load(directory).data.to_dict()
            sample_dir = directory
        parts = [
            "# Review einer Fahrszene",
            "Fakten, Modellantworten und manuelle Erwartungen sind getrennt dokumentiert. "
            "Die Gegenüberstellung enthält keine automatischen Qualitäts-KPIs.",
            "## Szenendaten",
            fenced(json_text(data), "json"),
        ]
        image = directory / "camera.jpg"
        if image.exists():
            parts.append(f"![Kamerabild]({file_link(image, output.parent)})")
        for name in ("scene_all.html", "scene_relevant.html"):
            path = sample_dir / name
            if path.exists():
                parts.append(f"[{name}]({file_link(path, output.parent)})")
        annotation = (validation_root or directory) / "ground_truth.yaml"
        if annotation.exists():
            parts.extend(
                (
                    "## Manuelle Ground Truth",
                    fenced(annotation.read_text(encoding="utf-8"), "yaml"),
                )
            )
        prompts = sorted((directory / "prompts").glob("*/prompt.txt")) if is_run else []
        parts.extend(prompt_review(path.parent) for path in prompts)
        results = (
            sorted((directory / "models").glob("*/*/result.json")) if is_run else []
        )
        parts.extend(result_review(path, validation_root) for path in results)
        if not results:
            parts.append("Noch keine Modellantworten vorhanden.")
        parts.append(
            "## Auftrag für eine neue Template-Version\n"
            "Untersuche Darstellungsfehler und fehlende Informationen. "
            "Erstelle ein neues Python-Template mit derselben Schnittstelle. "
            "Keine Ground-Truth-Antworten oder feste Szenenwerte in den Prompt übernehmen. "
            "Die neue Variante separat registrieren und auch an anderen Samples prüfen."
        )
        with output.open("x", encoding="utf-8") as stream:
            stream.write("\n\n".join(parts) + "\n")
        return output
