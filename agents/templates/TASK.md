# TASK-ID: kurzer Titel

| Feld | Wert |
|---|---|
| Modus | `plan`, `research` oder `implement` |
| Status | `backlog`, `active`, `review`, `blocked` oder `done` |
| Auftrag / Autorisierung | Aktueller expliziter Auftrag oder „noch nicht gestartet“. |
| Koordinator | Zuständiger Hauptagent / Sitzung. |
| Stand | Datum, Git-HEAD und relevante uncommittete Änderungen. |

## Ziel und Abgrenzung

Problem, erwartetes Ergebnis, ausdrücklich nicht beauftragter Umfang.

## Eingaben und Abhängigkeiten

Vorhandene Pläne, Dateien, Daten und bereits entschiedene Schnittstellen.
Fehlende notwendige Voraussetzungen konkret nennen.

## Abnahmekriterien

- Beobachtbares Ergebnis 1.
- Relevante Regression beziehungsweise Quellen-/Referenzqualität.
- Tatsächliche passende Validierung und Review.

## Dateizuständigkeiten

| Rolle | Exklusive Schreibdateien | Erwartete Übergabe |
|---|---|---|
| code_analyst | Zugewiesener Analysebericht | Konkreter Änderungsbericht. |
| implementer | Explizite Produktivdateien | Umsetzung und Abweichungen. |
| test_engineer | Explizite Testdateien | Testresultate. |
| reviewer | Eigener Reviewbericht | Belegte Findings. |

Nur tatsächlich benötigte Rollen eintragen. Koordinator besitzt Statusdateien.

## Ergebnisse und offene Punkte

Berichte verlinken, erledigte Kriterien und tatsächliche Befehle dokumentieren.
Bei `blocked`: fehlende Voraussetzung und nötigen nächsten Schritt nennen.
