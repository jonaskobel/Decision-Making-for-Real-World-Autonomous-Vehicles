# Agenten für dieses Forschungsprojekt

## Direkt aus dem Terminal starten

Im Projektordner genügt jetzt:

```bash
./agents/run list
./agents/run T-001
```

`T-001` wird vollständig nach seinem Taskblatt bearbeitet. Der Starter findet die
projektlokale vollständige Codex-Installation selbst; Alias, Homebrew und ein
versionsabhängiger VS-Code-Pfad sind nicht nötig. Das Terminal kann arbeiten,
während eine andere Codex-Sitzung andere Dateien bearbeitet.

Weitere gezielte Aufrufe:

```bash
./agents/run R-001
./agents/run T-001 --plan
./agents/run T-001 --dry-run
./agents/run --check
```

`--plan` beschränkt den Auftrag auf Analyse und Planung. `--dry-run` zeigt nur
den vorbereiteten Aufruf. `--check` prüft ausschließlich Binary und Version,
nicht den tatsächlichen Agentenstart.

Pro Lauf entsteht ein eigener Ordner unter `agents/reports/<task-id>/` mit
`run.log` und `summary.md`. Die Ausgabe wird gleichzeitig im Terminal angezeigt.
Das Terminal offen lassen; `Ctrl+C` bricht den laufenden Auftrag ab. Zwei
Sitzungen dürfen nicht gleichzeitig dieselben Produktiv- oder Statusdateien
bearbeiten. Nicht dieselbe Aufgabe zweimal parallel starten.

### Installation auf einem weiteren Rechner

Auf diesem Mac wurde die vollständige CLI projektlokal installiert. Nach einem
frischen Checkout einmalig, bei vorhandenem Node.js/npm:

```bash
./agents/run setup
```

Die offizielle npm-Installation bleibt unter `agents/.runtime/` und wird nicht
mit Git versioniert. Der Starter verändert weder globale Programme noch
Shell-Aliases. Ein explizites `PROJECT_CODEX_BIN` kann eine andere ausführbare
CLI vorgeben; ansonsten hat das lokale Paket Vorrang vor PATH und Erweiterungen.
Falls eine Anmeldung fehlt, einmalig die lokale CLI interaktiv aufrufen:

```bash
./agents/.runtime/codex/node_modules/.bin/codex --no-daemon login
```

Das benötigt keinen zusätzlichen API-Schlüssel, wenn der vorhandene
ChatGPT-/Codex-Zugang verwendet wird. Der Starter übernimmt die gespeicherte
CLI-Anmeldung und die bestehenden Modell-/Provider-Einstellungen.

### Warum die bisherigen Befehle scheiterten

Die VS-Code-Erweiterung enthielt eine CLI-Binary, aber kein vollständiges Paket
für deren normalen Daemon-Start. `--version` konnte funktionieren, während der
Auftrag selbst mit „no complete local package“ abbrach. Deshalb verwendet der
Starter bevorzugt das vollständige lokale npm-Paket und startet mit `--no-daemon`.
Er verwendet reguläre Sitzungshistorie; ein `--ephemeral`-Test konnte hier keine
Kontexte für Unteragenten laden.

Die aktuelle Laufzeitprüfung steht im [Terminal-Setupbericht](reports/A-001/closure.md).

Ein Hauptagent koordiniert klar begrenzte Spezialisten. Code, Forschung und
Berichte teilen sich denselben Projektkontext, aber nicht dieselben
Schreibzuständigkeiten. Die Konfiguration setzt auf die vorhandene
Codex-Delegation; ein eigenes Agenten-Framework oder zusätzliche API-Schlüssel
sind für diese Einrichtung nicht nötig.

## Einstieg

Codex im Projektroot in einer **neuen Sitzung** öffnen. Die neue
[Root-Anweisung](../AGENTS.md) bildet den Einstieg. Die native
[Rollenregistrierung](../.codex/config.toml) wird für ein in Codex als
vertrauenswürdig geöffnetes Projekt eingelesen; in einem nicht vertrauenswürdigen
Projekt werden projektlokale `.codex/`-Layer übersprungen. Die Einrichtung ändert
keine persönlichen Trust-Einstellungen. In einer bereits laufenden Sitzung kann der Hauptagent die
Rollenanweisungen manuell lesen; neu registrierte Rollennamen sind dort nicht
automatisch als bereits verfügbare Werkzeuge nachgewiesen.

Danach einen konkreten Auftrag formulieren:

```text
Analysiere T-001 nach agents/WORKFLOW.md.
Nutze code_analyst und einen unabhängigen Reviewer.
Erstelle den Änderungsbericht; Produktivcode nicht ändern.
```

Oder ausdrücklich umsetzen:

```text
Setze T-001 aus agents/TASKS.md um.
Übernimm als Hauptagent die Koordination. Erstelle zuerst den konkreten
Änderungsbericht, friere die Schnittstelle ein und delegiere Implementierung
und Tests mit getrennten Dateien. Lass den fertigen Diff unabhängig prüfen.
Beachte agents/CODING_PRINCIPLES.md und schließe die relevanten Tests ab.
```

Oder wissenschaftlich recherchieren:

```text
Bearbeite R-001 im Research-Modus.
Nutze researcher für Primärquellen und code_analyst für den Projektbezug.
Bewerte Neuheitspotenzial, Aufwand und Experimente im verbleibenden Zeitrahmen.
Erstelle einen Bericht mit klar getrennten Quellenbefunden und Empfehlungen.
```

Die Beispiele sind Startaufträge und werden durch Lesen dieser Datei nicht
ausgeführt. Der vorhandene Timestamp-Plan ist als offene Aufgabe erhalten.

## Rollen

| Rolle | Zuständigkeit | Schreibumfang |
|---|---|---|
| `coordinator` | Aufträge, Schnittstellen, Status, Dateibesitz und Ergebnisintegration | Taskunterlagen und eigene Abschlussberichte; gezielte Integration. |
| `code_analyst` | Codepfade, Auswirkungen, Alternativen und Änderungsbericht | Nur ausdrücklich zugewiesene Analyseberichte. |
| `implementer` | Beauftragte Änderungen klein und nachvollziehbar implementieren | Nur zugewiesene Implementierungsdateien und eigener Report. |
| `test_engineer` | Unabhängige Verhaltenstests und Testnachweise | Zugewiesene Testdateien und Validierungsbericht. |
| `reviewer` | Fertigen Diff auf konkrete Fehler und Regressionen prüfen | Eigener Reviewbericht, keine Produktivänderungen. |
| `researcher` | Paper, verwandte Projekte, Quellenbewertung und Empfehlungen | Zugewiesene Forschungsberichte; keine Implementierung. |

Der Hauptagent ist normalerweise selbst der Koordinator. Nicht jedes Problem
braucht alle Rollen. Kleine Arbeit bleibt klein; bei größeren Aufgaben werden
unabhängige Fragen parallel bearbeitet. Unteragenten dürfen weiter delegieren,
teilen sich aber das Budget von höchstens drei parallelen Unteragenten.

## Aufbau

```text
AGENTS.md                         kurzer Projekteinstieg im Root
.codex/config.toml                native Rollenregistrierung und Threadlimit
agents/
  AGENTS.md                       gemeinsame Regeln
  PROJECT_CONTEXT.md              kompakter Fachkontext
  CODING_PRINCIPLES.md             vorhandene Coding-Regeln
  WORKFLOW.md                     Ablauf, Status und Zuständigkeiten
  TASKS.md                        zentrales Aufgabenregister
  roles/*.toml                    rollenspezifische Codex-Konfigurationslayer
  templates/                      Task-, Änderungs-, Research- und Reviewvorlagen
  projects/                       bestehende Pläne und konkrete Taskblätter
  reports/                        tatsächliche Ergebnisse nach Task-ID
  validate_setup.py               lokale Struktur-/Konfigurationsprüfung
  run                             ausführbarer Taskstarter für das Terminal
  tests/test_run.py               Tests mit Fake-CLI ohne Modellaufrufe
```

Alle fachlichen Agentenunterlagen liegen hier. Zwei kleine Dateien außerhalb
dieses Ordners verbinden sie mit Codex. Eine nur in `agents/` liegende
`AGENTS.md` wäre kein automatischer Einstieg für Arbeiten unter `src/`.

## Native Anbindung und Grenzen

Die Rollen werden über `[agents.<name>]` in `.codex/config.toml` registriert.
`config_file` verweist relativ zu dieser Datei auf `agents/roles/`. Diese
Dateien sind **Konfigurationslayer** mit `developer_instructions`, nicht
automatisch gesuchte Standalone-Agenten. Modell und Reasoning werden nicht
fest vorgegeben, sondern von der aufrufenden Sitzung geerbt.

Die Rollen wechseln keine Sandbox, Berechtigungen oder Provider. „Keinen
Produktivcode ändern“ ist eine Arbeitsanweisung, keine separat durchgesetzte
Dateisandbox. Die Projektkonfiguration setzt auch keine Konten- oder
Clientlimits außer Kraft.

Aktuelle offizielle Grundlagen: [Rollen und Delegation](https://learn.chatgpt.com/docs/agent-configuration/subagents),
[Konfigurationsreferenz](https://learn.chatgpt.com/docs/config-file/config-reference)
und [AGENTS.md-Auflösung](https://learn.chatgpt.com/docs/agent-configuration/agents-md).
Die Voraussetzung für projektlokale Konfiguration beschreibt
[Config basics](https://learn.chatgpt.com/docs/config-file/config-basic).
Die ursprüngliche Rollenregistrierung wurde am 12. November 2026 mit CLI
`0.164.0-alpha.11.1` geprüft. Der Terminalstarter verwendet das inzwischen
vollständig installierte lokale Paket; Details stehen im aktuellen Terminalbericht.

## Prüfung und tägliche Nutzung

Statische Prüfung mit Python ab 3.11, ohne Netzwerk und Modellaufruf:

```bash
python agents/validate_setup.py
```

Die Prüfung kontrolliert Registrierung, Rollenlayer, Pfade und lokale
Markdown-Links. Sie belegt keinen erfolgreichen Agentenstart oder bestandenes
Produktfeature. Den tatsächlichen Umfang der Einrichtung dokumentiert der
[Setupbericht](reports/A-000/setup.md).

In der Codex-CLI zeigt `/subagents` die Unteragenten. Der lokal verfügbare
Befehl `codex agents` öffnet die Übersicht bestehender Sitzungen. Tasks starten
mit einem ausdrücklichen Auftrag in einer Codex-Sitzung. Es gibt keinen
heimlich laufenden Hintergrundprozess, der das gesamte Backlog abarbeitet.

Neue Aufgabe: Vorlage kopieren, Ziel und Kriterien ausfüllen, im Register
verlinken und gezielt beauftragen. Für neue Forschung zuerst vorhandene
[Recherche](../research/README.md) und [Paper-Roadmap](../research/PAPER_ROADMAP.md)
nutzen. Eine Empfehlung mit hoher Relevanz kann trotzdem außerhalb des
verfügbaren Zeit- oder Datenbudgets liegen.
