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
| ACTION-VARIANT | Kompaktes Action Set mit neun Codes in die LLM-Pipeline integrieren | implement | done | Hauptagent + Implementierer + Testagent + Reviewer | [Abschluss](reports/ACTION-VARIANT/integration-closure.md), [Tests](reports/ACTION-VARIANT/integration-tests.md), [Review](reports/ACTION-VARIANT/integration-review.md); 12 Tests erfolgreich, v1-Prompttexte unverändert |
| ACTION-JUSTIFICATION | Kurze Seitenbegründungen und eindeutige Planungskandidaten als v3 ergänzen | implement | done | Hauptagent + Testagent + Reviewer | [Abschluss](reports/ACTION-VARIANT/justification-closure.md), [Tests](reports/ACTION-VARIANT/justification-tests.md), [Review](reports/ACTION-VARIANT/justification-review.md); 23 Tests erfolgreich |
| ACTION-SHORTENING | v3-Anweisungen verkürzen und Prüfschema aus dem Modell-Prompt entfernen | implement | done | Hauptagent + Testagent + Reviewer | [Abschluss](reports/ACTION-VARIANT/shortening-closure.md), [Tests](reports/ACTION-VARIANT/shortening-tests.md), [Review](reports/ACTION-VARIANT/shortening-review.md); 33 Tests erfolgreich, 4.792 auf 783 Anweisungstokens |
| R-001 | Forschungsrichtung und Experimente anhand enger Primärliteratur bewerten | research | backlog | Noch nicht zugewiesen | [Taskblatt](projects/R-001.md) |
| R-002 | Quellen und Entwurf für kompakte, flache Lückentext-Prompts für kleine lokale Modelle | research | done | Hauptagent + Recherche-Agent | [Taskblatt](projects/R-002.md), [Recherchebericht](reports/R-002/research-report.md), [Projektnotizen](reports/R-002/project-notes.md); sieben Quellen, konkreter Blockentwurf und Evaluationsplan; keine Implementierung |
| SAMPLE-CONTEXT-CAMERAS-20261128 | Sample-Daten kompatibel um Kontext, Historie und Seitenkameras ergänzen | implement | done | Hauptagent + Implementierer + Testagent + Reviewer | [Abschluss](reports/SAMPLE-CONTEXT-CAMERAS-20261128/closure.md), [Review](reports/SAMPLE-CONTEXT-CAMERAS-20261128/review.md); 39 neue Tests grün, echter Bagvergleich mit unveränderten Daten/12 Prompttexten; Branch `sample-data-context-cameras` |
| CONTEXT-PROMPT-EXPERIMENTS-20261128 | Drei getrennte Prompt-/Auswahlversuche für scene2.1 bereitstellen | implement | done | Hauptagent + Implementierer + Testagent + Reviewer | [Abschluss](reports/CONTEXT-PROMPT-EXPERIMENTS-20261128/closure.md), [Review](reports/CONTEXT-PROMPT-EXPERIMENTS-20261128/review.md); 39 neue Tests grün, drei echte Starterläufe plus späterer Vergleichspunkt |
| CONTEXT-PROMPT-V2-20261129 | Drei v2-Kontextprompts mit geklärtem Aktionsblock und Previews für scene2.1 erstellen | implement | done | Hauptagent + Implementierer + Testagent + Reviewer | [Abschluss](reports/CONTEXT-PROMPT-V2-20261129/closure.md); 74 LLM-Tests bestanden, drei echte Preview-Läufe |

Die frühere Datei enthielt den Timestamp-Implementierungsprompt. Er bleibt unter
[ursprünglicher Auftrag](projects/TIMESTAMP_SAMPLING_REQUEST.md) erhalten. Im
damaligen Agentensetup wurde dieses Produktfeature nicht implementiert; der aktuelle
T-001-Stand steht in der Tabelle und im Taskblatt.
