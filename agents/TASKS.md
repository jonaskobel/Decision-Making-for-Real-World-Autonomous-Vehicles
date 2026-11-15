# Aufgabenregister

Nur der Koordinator aktualisiert diese Übersicht. Ein Backlog-Eintrag startet
keine Arbeit; der aktuelle Nutzerauftrag bestimmt Umfang und Modus.
Regeln: [WORKFLOW.md](WORKFLOW.md). Neue Aufgaben: [Vorlage](templates/TASK.md).

| ID | Ziel | Modus | Status | Verantwortlich | Auftrag / Ergebnisse |
|---|---|---|---|---|---|
| A-000 | Agentensystem für dieses Repository einrichten | implement | done | Hauptagent | [Setupbericht](reports/A-000/setup.md), [Review](reports/A-000/review.md) |
| A-001 | Direkt ausführbaren Terminalstarter und vollständige CLI herstellen | implement | done | Hauptagent | [Taskblatt](projects/A-001.md), [Terminalbericht](reports/A-001/closure.md) |
| T-001 | Folgesample zu explizitem Replay-Zeitpunkt nach WAIT ermöglichen | implement | done | Hauptagent | [Taskblatt](projects/T-001.md), [Abschluss](reports/T-001/20261112T215629.045381Z-23475/closure.md), [Review](reports/T-001/20261112T215629.045381Z-23475/review.md); 14 neue Tests grün, Gesamtlauf 53/54 (bestehende fehlende example.yml) |
| TIMELINE-INTEGRATION | Rosbag-Übersicht als dritten Pipeline-Plot integrieren | implement | done | Hauptagent + Testagent + Reviewer | [Abschluss](reports/TIMELINE-INTEGRATION/closure.md), [Tests](reports/TIMELINE-INTEGRATION/tests.md), [Review](reports/TIMELINE-INTEGRATION/review.md); 27 Tests und echter Rosbag-Lauf erfolgreich |
| BATCH-SAMPLES | Erstes Sample pro Szenenalias ohne Prompts oder Modelllauf exportieren | implement | done | Hauptagent + Reviewer | [Abschluss](reports/BATCH-SAMPLES/closure.md), [Review](reports/BATCH-SAMPLES/review.md); drei Tests erfolgreich |
| R-001 | Forschungsrichtung und Experimente anhand enger Primärliteratur bewerten | research | backlog | Noch nicht zugewiesen | [Taskblatt](projects/R-001.md) |
| R-002 | Quellen und Entwurf für kompakte, flache Lückentext-Prompts für kleine lokale Modelle | research | done | Hauptagent + Recherche-Agent | [Taskblatt](projects/R-002.md), [Recherchebericht](reports/R-002/research-report.md), [Projektnotizen](reports/R-002/project-notes.md); sieben Quellen, konkreter Blockentwurf und Evaluationsplan; keine Implementierung |

Die frühere Datei enthielt den Timestamp-Implementierungsprompt. Er bleibt unter
[ursprünglicher Auftrag](projects/TIMESTAMP_SAMPLING_REQUEST.md) erhalten. Im
damaligen Agentensetup wurde dieses Produktfeature nicht implementiert; der aktuelle
T-001-Stand steht in der Tabelle und im Taskblatt.
