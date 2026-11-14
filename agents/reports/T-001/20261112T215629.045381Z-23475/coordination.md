# Koordination T-001

12. November 2026 · Hauptagent · Modus `implement`.
Basis: HEAD `54c81061b569190233eba1fd9b66ee2bd8e1dfdf`.
Auftrag: [T-001](../../../projects/T-001.md).

## Scope und Dateibesitz

Öffentliche Schnittstelle: `sample_at(source, *, timestamp_ns: int,
config_path=None) -> LLMSample | None`, gemäß
[Änderungsbericht](change-report.md). Keine LLM-Steuerung, kein Scheduler,
keine neue Implementierungsklasse. Keine Commits, Pushes oder Publikationen.

Vor paralleler Implementierung und Testarbeit festgelegter exklusiver Besitz:

| Agent / registrierte Rolle | Schreibdateien |
|---|---|
| `analysis` / `code_analyst` | Nur [change-report.md](change-report.md) |
| `implementation` / `implementer` | `src/scene_pipeline/{pipeline.py,types.py,analysis/ego_path.py,output/sample.py,output/plots.py}` und [implementation.md](implementation.md) |
| `tests` / `test_engineer` | `src/scene_pipeline/tests/test_timestamp_sampling.py` und [validation.md](validation.md) |
| Hauptagent / Koordination | `src/scene_pipeline/README.md`, Taskblatt, Register und integrierte Laufberichte |
| Unabhängiger `reviewer` nach fertigem Diff | Nur eigener Reviewbericht; keine Produktiv- oder Teständerungen |

Alle Laufberichte liegen ausschließlich in diesem Verzeichnis. Analyst hat vor
Produktivänderung berichtet. Testagent arbeitet unabhängig auf Basis des
öffentlichen Vertrags; Reviewer prüft anschließend den tatsächlichen Diff.

## Ausgangszustand und erster Testlauf

Vorhandene Nutzeränderungen: `.gitignore`, gelöschte Rootdatei
`CODING_PRINCIPLES.md`, Root-`README.md`, unversionierte `.codex/`, `AGENTS.md`
und `agents/`. Diese Änderungen werden erhalten. Produktivcode und Tests waren
zu Beginn unverändert.

Vor Produktivänderung ausgeführt:

```bash
PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python -m unittest discover -s src/scene_pipeline/tests -v
```

Ergebnis: 40 Tests, davon 39 erfolgreich, ein Fehler in
`test_io_state.ReaderTests.test_config_load_and_invalid_tick`:
`FileNotFoundError` für `src/scene_pipeline/example.yml`. Dieser Vorbefund wird
nicht als Regression oder erfolgreiche Gesamtprüfung dargestellt. Eine
fachfremde Reparatur gehört nicht zum T-001-Auftrag. Default-Python fehlen laut
Testagent Abhängigkeiten; deshalb wird die vorhandene `dl`-Umgebung verwendet,
ohne Pakete zu installieren.
