# A-000: Einrichtung des Agentensystems

Datum: 12. November 2026. Modus: `implement`. Status: `done` für die
Einrichtung mit den unten dokumentierten Validierungsgrenzen.
Basis: Git-HEAD `54c8106` plus vorhandene uncommittete Nutzeränderungen.

## Auftrag und Ausgangslage

Der Nutzer hat ein Agentensystem im Ordner `agents/` beauftragt: Codeanalyse,
Änderungsberichte, Implementierung, Tests/Review und wissenschaftliche Recherche
mit Projektkoordination.

Vor Beginn bereits vorhanden: `agents/AGENTS.md`, die nach `agents/` verschobenen
Coding Principles, ein Implementierungsprompt in `agents/TASKS.md` und der
Timestamp-Plan unter `agents/projects/`. Die Root-Datei `CODING_PRINCIPLES.md`
war bereits durch den Nutzer entfernt/verschoben. Diese Änderung wurde erhalten.

## Umsetzung

- Root-AGENTS als kurzer Einstieg und native `.codex/config.toml` als Rollenbrücke.
- Sechs zentrale Rollenlayer; keine Modelle, Provider oder Berechtigungen erzwungen.
- Gemeinsame Arbeitsregeln, Kontext, Workflow, Taskregister und vier Berichtsvorlagen.
- Ursprünglichen Timestamp-Auftrag erhalten und separat als Backlog-Task verknüpft.
- Research-Aufgabe mit engem Umfang als nicht gestarteten Backlog-Kandidaten erfasst.
- Verschobene lokale Verweise in Coding Principles und Timestamp-Plan korrigiert;
  keine fachlichen Coding-Regeln geändert.
- Statischen Validator ohne externe Abhängigkeiten oder Modellaufruf ergänzt.

Die Produktivpipeline, Modellimplementierungen und Experimente wurden für dieses
Setup nicht verändert. Das Timestamp-Feature wurde nicht ausgeführt.

## Tatsächliche Validierung

| Prüfung | Ergebnis |
|---|---|
| `python agents/validate_setup.py` | Exit 0: sechs Rollen und 19 Markdown-Dateien, Konfigurationslayer und lokale Links geprüft. |
| Isolierte temporäre Python-Fixtures | Neun Fälle erfolgreich: gültige Struktur, ungültiges TOML, falscher Threadlimit-Typ, fehlende Rollen-Datei, verbotene Layer-Einstellung, unregistrierte Rolle, kaputter Link, fehlende Root-Brücke, falscher Instruktionstyp. |
| `codex features list` | Exit 0; lokaler CLI-Bootstrap funktioniert und `multi_agent` ist aktiv. Kein Nachweis eines Rollen-Spawns. |
| CLI mit falschem `config_file`-Typ beziehungsweise falschem Threadlimit-Typ | Beide Konfigurationen wurden mit Exit 1 abgewiesen; nur temporäre Kommandozeilen-Overrides, keine Dateiänderungen. |
| `git diff --check` | Erfolgreich. |
| Vergleich mit `git show HEAD:CODING_PRINCIPLES.md` | Fachlicher Inhalt nach Normalisierung der Markdown-Linkziele identisch. |
| Diff für `src`, `dev` und `experiments` | Keine Änderungen. Bestehende Produktivtests wurden deshalb für dieses Setup nicht zusätzlich ausgeführt. |
| [Unabhängiges Review](review.md) | Ein P2-Dokumentationsbefund zur Vertrauensstellung korrigiert und gezielt nachgeprüft; keine verbleibenden Findings. |

Die Struktur-Fixtures wurden unter `/private/tmp` aufgebaut, über die echten
Prüffunktionen ausgeführt und anschließend entfernt. Sie benötigen keine
Projektpakete, Netzwerkanfragen oder Modellaufrufe. Während der Einrichtung
wurden vorhandene Delegationswerkzeuge für unabhängige Analyse, Prüferstellung
und Review verwendet; das ist nicht dasselbe wie ein Start der neu
registrierten nativen Rollen.

Eine lokale Konfigurationsprüfung ist kein erfolgreicher Agenten-Spawn. Ein
Versuch mit `codex debug prompt-input` war in dieser Ausführungsumgebung bereits
vor Ausgabe durch `Operation not permitted` begrenzt. Ein realer neuer nativer
Rollen-/Sitzungsstart ist nicht verifiziert. Die Projektkonfiguration setzt eine
vertrauenswürdige Projektöffnung voraus; persönliche Trust-/Sandbox-Einstellungen
wurden nicht verändert.

## Verifizierte Dokumentationsgrundlage

- [Native Rollen](https://learn.chatgpt.com/docs/agent-configuration/subagents)
- [Config-Layer und relative Pfade](https://learn.chatgpt.com/docs/config-file/config-reference)
- [Root-/Unterordner-Anweisungen](https://learn.chatgpt.com/docs/agent-configuration/agents-md)

Quellen am 12. November 2026 gelesen; lokal `codex-cli 0.164.0-alpha.11.1`.

## Nutzung und Grenzen

Neue Codex-Sitzung im Repository starten, den gewünschten Task/Modus benennen
und die Rollen gezielt delegieren lassen. Es wurde kein dauerhafter Worker,
Scheduler oder automatisch laufender Research-Dienst installiert.

Der Timestamp-Auftrag T-001 und die Forschungsidee R-001 bleiben im Backlog.
Der aktuelle Setup-Auftrag ist abgeschlossen; diese zwei Aufgaben wurden nicht
als zusätzliche Arbeit ausgeführt. Einstieg: [agents/README.md](../../README.md).
