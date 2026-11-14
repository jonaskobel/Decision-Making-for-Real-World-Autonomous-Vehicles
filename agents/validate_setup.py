#!/usr/bin/env python3
"""Validate local agent wiring and documentation without starting an agent.

Run with Python >= 3.11: ``python agents/validate_setup.py``.
"""

from pathlib import Path
import re
import sys
from urllib.parse import unquote

if sys.version_info < (3, 11):
    print("FEHLER: Dieser Prüfer benötigt Python >= 3.11 (tomllib). "
          "Die Projekt-Codebasis unterstützt weiterhin Python 3.10.", file=sys.stderr)
    raise SystemExit(1)

import tomllib


ROOT = Path(__file__).resolve().parents[1]
ROLES = {"coordinator", "code_analyst", "implementer", "test_engineer", "reviewer", "researcher"}
LAYER_KEYS = {"developer_instructions", "model", "model_reasoning_effort",
              "model_reasoning_summary", "model_verbosity"}
AGENT_SETTINGS = {"enabled", "max_concurrent_threads_per_session", "max_threads",
                  "default_subagent_model", "default_subagent_reasoning_effort",
                  "interrupt_message"}
LINK = re.compile(r'\]\(\s*(?:<([^>]+)>|([^\s)]+))(?:\s+["\'][^)]*)?\s*\)')
REFERENCE = re.compile(r'^ {0,3}\[(?!\^)[^\]]+\]:\s*(?:<([^>]+)>|(\S+))')


def label(path):
    """Return a concise path while preserving outside-repository locations."""
    return str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)


def load_toml(path, errors):
    """Read one TOML mapping, collecting file and syntax errors."""
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, tomllib.TOMLDecodeError) as error:
        errors.append(f"{label(path)}: {error}")
        return None


def check_roles(errors):
    """Validate the project configuration and all registered role layers."""
    config_path = ROOT / ".codex/config.toml"
    document = load_toml(config_path, errors)
    agents = None if document is None else document.get("agents")
    if not isinstance(agents, dict):
        if document is not None:
            errors.append(".codex/config.toml: [agents] fehlt oder ist keine Tabelle.")
        return 0
    if agents.get("enabled") is not True:
        errors.append(".codex/config.toml: agents.enabled muss true sein.")
    limit = agents.get("max_concurrent_threads_per_session")
    if type(limit) is not int or limit < 1:
        errors.append(".codex/config.toml: agents.max_concurrent_threads_per_session "
                      "muss eine positive Ganzzahl sein.")
    for key in AGENT_SETTINGS & agents.keys():
        expected = bool if key in {"enabled", "interrupt_message"} else (
            int if key in {"max_threads", "max_concurrent_threads_per_session"} else str)
        value = agents[key]
        if type(value) is not expected or (expected is str and not value.strip()):
            errors.append(f".codex/config.toml: agents.{key} benötigt {expected.__name__}.")
    names = agents.keys() - AGENT_SETTINGS
    for name in sorted(ROLES - names):
        errors.append(f".codex/config.toml: Registrierung [agents.{name}] fehlt.")
    registered = set()
    for name in sorted(names):
        role = agents[name]
        where = f".codex/config.toml: agents.{name}"
        if not isinstance(role, dict):
            errors.append(f"{where} muss eine Tabelle sein.")
            continue
        for key in ("description", "config_file"):
            if not isinstance(role.get(key), str) or not role[key].strip():
                errors.append(f"{where}.{key} muss eine nicht leere Zeichenkette sein.")
        if not isinstance(role.get("config_file"), str) or not role["config_file"].strip():
            continue
        path = (config_path.parent / role["config_file"]).resolve()
        if not path.is_relative_to(ROOT):
            errors.append(f"{where}.config_file liegt außerhalb des Repositorys: {path}")
            continue
        expected = (ROOT / "agents/roles" / f"{name}.toml").resolve()
        if path != expected:
            errors.append(f"{where}.config_file muss auf agents/roles/{name}.toml zeigen.")
        if path in registered:
            errors.append(f"{where}: Rollen-Datei mehrfach registriert: {label(path)}")
        registered.add(path)
        layer = load_toml(path, errors)
        if layer is None:
            continue
        for key in sorted(layer.keys() - LAYER_KEYS):
            errors.append(f"{label(path)}: nicht erlaubte Layer-Einstellung '{key}'.")
        for key in sorted(layer.keys() & LAYER_KEYS):
            if not isinstance(layer[key], str) or not layer[key].strip():
                errors.append(f"{label(path)}: '{key}' muss eine nicht leere Zeichenkette sein.")
        if "developer_instructions" not in layer:
            errors.append(f"{label(path)}: developer_instructions fehlt.")
    for path in sorted((ROOT / "agents/roles").rglob("*.toml")):
        if path.resolve() not in registered:
            errors.append(f"{label(path)}: Rollen-TOML ist nicht registriert.")
    return len(registered)


def markdown_targets(text):
    """Yield rendered inline/reference link targets, excluding fenced code."""
    fence = None
    for number, line in enumerate(text.splitlines(), 1):
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if marker:
            token = marker.group(1)
            if fence is None:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence):
                fence = None
            continue
        if fence is not None:
            continue
        line = re.sub(r"`+[^`]*`+", "", line)
        matches = list(LINK.finditer(line))
        reference = REFERENCE.match(line)
        if reference:
            matches.append(reference)
        for match in matches:
            yield number, match.group(1) or match.group(2)


def check_markdown(errors):
    """Check local links and the root instruction bridge."""
    root_guide = ROOT / "AGENTS.md"
    documents = (ROOT / "agents").rglob("*.md")
    files = [root_guide, *sorted(
        path for path in documents
        if ".runtime" not in path.relative_to(ROOT / "agents").parts
    )]
    bridge = False
    for path in files:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            errors.append(f"{label(path)}: {error}")
            continue
        for number, target in markdown_targets(text):
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            target = unquote(target.split("#", 1)[0].split("?", 1)[0])
            if not target:
                continue
            resolved = (path.parent / target).resolve()
            if path == root_guide and resolved == ROOT / "agents/AGENTS.md":
                bridge = True
            if not resolved.exists():
                errors.append(f"{label(path)}:{number}: lokales Linkziel fehlt: {target}")
    if not bridge:
        errors.append("AGENTS.md: Markdown-Link auf agents/AGENTS.md fehlt.")
    return len(files)


def main():
    """Print diagnostics and return nonzero if the setup is inconsistent."""
    errors = []
    roles = check_roles(errors)
    documents = check_markdown(errors)
    if errors:
        print(f"Agenten-Setup: {len(errors)} Fehler.", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    print(f"Agenten-Setup OK: {roles} Rollen und {documents} Markdown-Dateien geprüft.")
    print("Statische Prüfung; keine Agenten gestartet, keine Netzwerk-/Modellaufrufe.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
