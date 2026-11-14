# Review: A-001

Unabhängiger Reviewer: `runtime_diagnosis`; 12. November 2026.
Basis: aktueller uncommitteter Stand des Terminalstarters, keine Änderungen
an der Produktivpipeline. Geprüft: [Starter](../../run),
[Tests](../../tests/test_run.py), [Dokumentation](../../README.md) und
[Git-Ausschluss](../../../.gitignore), ergänzend Aufgabenblatt und Projektregeln.

## Ergebnis

Keine relevanten offenen Findings im geprüften Umfang.

Der Starter verarbeitet ausdrücklich ausgewählte Taskblätter; ungültige IDs
starten kein Modell. `--plan` und Research haben ausdrückliche Umfangsgrenzen
im Auftrag. Die Einschränkung dieser Rollen und Modi ist eine Arbeitsanweisung
innerhalb derselben Workspace-Sandbox, wie in der Dokumentation beschrieben.
Taskregister und Dateibesitz bleiben beim Koordinator; die Dokumentation nennt
die notwendige Trennung paralleler Sitzungen.

Binary, Arbeitsverzeichnis und Prompt werden als getrennte Argumente ohne
Shellauswertung übergeben. Das vollständige lokale Paket hat Vorrang vor PATH
und Erweiterungsfallback; ein ungültiger expliziter Override scheitert sichtbar.
Jeder Lauf erhält ein eigenes Ausgabeziel, Terminal und Log bekommen dieselbe
Ausgabe; ein fehlerhafter CLI-Exitcode wird weitergegeben. Die Installation
verwendet einen lokalen npm-Prefix und lokalen Cache; der Starter schreibt
keine Shellkonfiguration und installiert keine globalen Programme.

## Tatsächliche Prüfung und Grenzen

- `PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -m unittest discover -s agents/tests -v`:
  10/10 erfolgreich, Apple-Python 3.9.
- `PYTHONDONTWRITEBYTECODE=1 /opt/miniconda3/bin/python3.14 -m unittest discover -s agents/tests -v`:
  10/10 erfolgreich, Python 3.14.
- `PYTHONDONTWRITEBYTECODE=1 /opt/miniconda3/bin/python3.14 agents/validate_setup.py`:
  sechs Rollen und 21 Markdown-Dateien erfolgreich geprüft. Der lokale
  Runtime-Baum wird nicht als Projektdokumentation behandelt.
- Ein Aufruf des Validators mit Apple-Python 3.9 wurde erwartungsgemäß mit dem
  ausdrücklichen Hinweis auf dessen Voraussetzung Python >= 3.11 abgewiesen;
  diese Voraussetzung betrifft den Validator und ist dokumentiert.

Die Tests verwenden eine ausführbare Fake-CLI und prüfen unter anderem
Leerzeichen in Pfaden, unveränderte Argumente, Moduswahl, Fehlercode und Logs.
In diesem Review wurden keine weiteren Modellaufrufe durchgeführt. Die
erfolgreichen echten Paket- und Delegationsprüfungen des Koordinators sind
separate Laufzeitnachweise. Die Timestamp-Aufgabe wurde nicht gestartet.

## Nachprüfung

Der zunächst bemerkte veraltete Python-Hinweis im Starter-Docstring ist auf
Python 3.9+ korrigiert und wurde gegengelesen. Die zusätzliche Promptvorgabe,
lokale Berichtslinks relativ zur jeweiligen Datei aufzulösen, ist enthalten.
