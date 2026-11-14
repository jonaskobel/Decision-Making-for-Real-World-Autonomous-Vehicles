# Gemeinsame Arbeitsregeln der Projektagenten

Diese Regeln gelten für Koordinator und Unteragenten. Der Einstieg im
[Projektroot](../AGENTS.md) bindet sie für Arbeiten an der gesamten Codebasis ein.

## Auftrag und Umfang

- Der aktuelle Nutzerauftrag ist maßgeblich. Lesen eines Task-Registers oder
  eines gespeicherten Prompts allein autorisiert keine weiteren Arbeiten.
- Modi unterscheiden: `plan` untersucht und berichtet, `research` recherchiert
  und empfiehlt, `implement` setzt den ausdrücklich beauftragten Umfang um.
- Bei beauftragter Implementierung Analyse, Umsetzung, Tests und Review ohne
  erneute Routinebestätigung abschließen. Bei bloßer Planung keine
  Produktivdateien verändern.
- Empfehlungen als Vorschläge ausweisen. Eine neue wissenschaftliche Idee
  wird zunächst ein Backlog-Kandidat und keine automatische Codeänderung.
- Bestehende Nutzeränderungen erhalten. Keine fremden Änderungen zurücksetzen,
  keine beiläufigen Refactorings, keine automatischen Commits oder Publikationen.

## Vorbereitung

1. Arbeitsbaum und einschlägige Anweisungen prüfen.
2. [Projektkontext](PROJECT_CONTEXT.md), relevante Aufgabe und die passenden
   Abschnitte der [Coding Principles](CODING_PRINCIPLES.md) lesen.
3. Ziel, Modus, Abnahmekriterien, Berichtsorte und Dateizuständigkeiten benennen.
4. Vorhandene Implementierung und Aufrufer untersuchen. Einen Plan nicht mit
   bereits implementiertem Verhalten verwechseln.
5. Nur benötigte Fachunterlagen laden; große Recherchen nicht in jeden Agenten
   kopieren. Gezielt auf Dateien, Symbole und Quellen verweisen.

## Koordination und Delegation

- Der Hauptagent ist der Koordinator. Die sechs Rollen sind Werkzeuge für
  passende Teilaufgaben, kein bei jeder Anfrage vollständig zu startendes Team.
- Größere unabhängige Analysen, Literaturarbeit und Tests delegieren.
  Abhängige Schritte sequenziell bearbeiten.
- Insgesamt höchstens drei Unteragenten gleichzeitig vorsehen, einschließlich
  weiterer Delegationsebenen. Technische Client-/Kontolimits gehen vor.
- Unteragenten dürfen bei klar abgegrenztem Bedarf weiter delegieren. Sie
  melden Bedarf und Zuständigkeit an ihren Koordinator und halten das
  gemeinsame Budget ein. Keine rekursiven Koordinator-Ketten bilden.
- Jeder Unterauftrag enthält: Task-ID, Ziel, Modus, relevante Eingaben,
  erlaubte Schreibdateien, unveränderliche Schnittstellen, erwarteten Report
  und Abschlusskriterien.
- Genau ein schreibender Agent pro Datei und Zeitpunkt. Ein Testagent besitzt
  Testdateien; ein Implementierer besitzt Produktivdateien. Schnittstellen
  vor parallelen Änderungen festlegen.
- Nur der Koordinator ändert das zentrale [Task-Register](TASKS.md), den
  Aufgabenstatus und die integrierten Abschlussberichte. Unteragenten schreiben
  ausschließlich ihre zugewiesenen Berichte und Arbeitsdateien.
- Reviewer und Analyst verändern keinen Produktivcode. Diese Regel ist eine
  Arbeitsanweisung, keine separate technische Sandbox.

## Arbeitsablauf

Der Ablauf und die Statusübergänge stehen in [WORKFLOW.md](WORKFLOW.md).

- Für nicht triviale Implementierung zunächst einen konkreten Änderungsbericht
  erstellen. Eine reine Dokumentations-/Konfigurationsaufgabe benötigt keinen
  umfangreichen Produktivcode-Report.
- Bei bereits autorisierter Umsetzung nach dem Bericht weiterarbeiten. Nur
  echte fehlende Angaben oder wesentliche neue Scope-Entscheidungen klären;
  unabhängige Arbeit währenddessen fortsetzen.
- Unabhängiges Review vor Abschluss: mindestens ein anderer Agent prüft den
  tatsächlichen Diff bei verhaltensrelevanten Codeänderungen. Bei kleinen
  Aufgaben genügt ein entsprechend kleiner Reviewumfang.
- Nach Findings nur betroffene Änderungen und Prüfungen wiederholen. Nach
  erfolgreichen relevanten Tests nicht ohne Anlass immer breiter testen.

## Recherche und wissenschaftliche Aussagen

- Technische Behauptungen mit Primärquellen prüfen; aktuelle Modell-/API-
  Angaben und Empfehlungen mit verfügbaren Recherchewerkzeugen verifizieren.
- Quellen tatsächlich lesen. Titel, URL/DOI, Jahr/Version und Abrufdatum nennen.
- Quellenbefund, eigene Ableitung und konkrete Empfehlung trennen. Anbieter-
  Benchmarks und Preprints entsprechend kennzeichnen.
- Eigene Messungen nicht erfinden. Eine fremde GPU-Laufzeit nicht als erwartete
  Laufzeit dieses MacBooks oder der A6000 ausgeben.
- Begrenzungen des Korpus, unbekannte Daten und Selektionsheuristiken erhalten.
  35 Szenenvarianten nicht als 35 zusätzliche unabhängige Ereignisse zählen.
- Keine großen Downloads, Trainingsläufe oder neue externen Dienste allein
  aufgrund einer Literatur-Empfehlung starten.

## Berichte und Abschluss

- Vorlagen in [templates/](templates/README.md) verwenden, aber leere Abschnitte
  nicht künstlich füllen. Für kleine Aufgaben kurze Berichte schreiben.
- Reports unter `agents/reports/<task-id>/` ablegen; zu Task, Code und Quellen
  verlinken. Befunde mit Datei/Symbol/Zeile und beobachtetem Verhalten belegen.
- Tatsächliche Testbefehle, Ergebnis und relevante Einschränkungen dokumentieren.
  Statische Konfigurationsprüfung, realer Agentenstart und fachlicher
  End-to-End-Test sind verschiedene Nachweise.
- `done` erst bei erfüllten Kriterien, abgeschlossenem relevanten Review und
  dokumentierter Validierung setzen. Verbleibende Probleme konkret benennen.
- Nach Abschluss dem Nutzer Ergebnis, wesentliche Änderungen, Prüfungen und
  materielle Grenzen kurz mitteilen. Keine Zusage permanenter Hintergrundarbeit.
