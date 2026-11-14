# Unabhängiges Review: A-000

Reviewer: delegierter `workflow_review`-Agent. Datum: 12. November 2026.
Basis: Git-HEAD `54c8106` plus tatsächlicher uncommitteter Arbeitsbaum.
Geprüft wurden Root-Anweisung, native Rollenregistrierung, gemeinsame Regeln,
Kontext, Workflow, Taskregister, sechs Rollenlayer, Vorlagen, Taskblätter,
Setupbericht und statischer Prüfer. Der Setupbericht war vereinbarungsgemäß
noch im Status laufender Validierung.

## Ergebnis

Ein Dokumentationsbefund zur nativen Aktivierung wurde gefunden und in der
gezielten Nachprüfung als behoben bestätigt. Keine verbleibenden wesentlichen
Findings im geprüften Umfang.

Die Timestamp-Aufgabe bleibt korrekt im Backlog. Der ursprüngliche Auftrag ist
als historischer Text erhalten; das Lesen des Registers autorisiert keine
Implementierung. Rollen, Dateibesitz und Unterdelegation sind nachvollziehbar
begrenzt. Die Einrichtung erzeugt keinen dauerhaften Task-Executor.

## Befund

### P2 – Voraussetzung für das Laden der Projektkonfiguration fehlt im Einstieg

- Stelle: [agents/README.md](../../README.md), Abschnitt „Einstieg“, Zeilen 11–16
  im zuerst geprüften Stand.
- Die Anleitung sagt, dass die native Rollenregistrierung beim nächsten
  Sitzungsstart eingelesen werde. Die notwendige Vertrauensstellung des Projekts
  wird dabei nicht genannt.
- Reproduktion/Voraussetzung: Codex mit einem als untrusted eingestuften Projekt
  starten. Nach der offiziellen Dokumentation werden dessen `.codex/`-Layer
  übersprungen; die sechs hier registrierten Rollen sind dann nicht durch diese
  Konfiguration verfügbar. Eine neue Sitzung allein löst dies nicht.
- Kleinste Korrektur: Im Einstieg knapp erklären, dass die projektbezogene
  Konfiguration nur bei einem als vertrauenswürdig geöffneten Projekt geladen
  wird. Keine Trust-Einstellungen automatisch ändern. Dies als Voraussetzung
  beziehungsweise Grenze der Validierung dokumentieren.
- Quelle tatsächlich gelesen: [OpenAI Config basics](https://learn.chatgpt.com/docs/config-file/config-basic),
  Markdownfassung, Absätze zu Projektlayern und Konfigurationspräzedenz;
  Abruf am 12. November 2026.

## Tatsächliche Prüfung

- `python agents/validate_setup.py`: erfolgreich, sechs Rollen und zunächst
  18 Markdown-Dateien geprüft. Der Report selbst entstand danach.
- `git diff --check`: erfolgreich.
- Vergleich `git show HEAD:CODING_PRINCIPLES.md` mit der verschobenen Datei,
  Markdown-Linkziele für den Vergleich normalisiert: Inhalt außer Linkzielen
  unverändert. Die vorhandenen Nutzerregeln wurden erhalten.
- Geprüft: relative `config_file`-Pfade führen von `.codex/config.toml` zu den
  jeweiligen Dateien unter `agents/roles/`; Rollenlayer enthalten nur
  `developer_instructions`, keine eigenmächtigen Modell-/Berechtigungswechsel.
- Geprüft: alleinige Statusverantwortung des Koordinators, disjunkte
  Schreibdateien, gemeinsames Unteragentenbudget und Rückführung von Reports.
- Geprüft: aktueller tracked Diff enthält nur README und die schon vor dem
  Setup vorhandene Entfernung der ursprünglichen Coding-Principles-Datei;
  Produktivpipeline und Tests wurden für dieses Setup nicht verändert.

## Grenzen

Dieses Review hat keinen neuen nativen Codex-Rollen-Spawn ausgeführt. Der
statische Prüfer belegt Struktur, TOML-Inhalte und Linkziele, nicht das tatsächliche
Laden eines vertrauenswürdigen Projektlayers, Modellzugriff oder erfolgreiche
Ausführung eines Produktfeatures. Der Setupbericht unterscheidet diese Nachweise
bereits ausdrücklich.

## Nachprüfung

Gezielte Nachprüfung am 12. November 2026 nach Korrektur durch den Koordinator:
Der Einstieg von `agents/README.md` nennt nun ausdrücklich das vertrauenswürdig
geöffnete Projekt als Voraussetzung, das Überspringen projektlokaler `.codex/`-
Layer bei fehlendem Trust und die unveränderten persönlichen Trust-Einstellungen.
Die einschlägige Config-basics-Quelle ist verlinkt.

**P2 behoben; keine verbleibenden Findings aus diesem Review.** Ausschließlich
die gemeldete Einstiegsdokumentation wurde nachgeprüft. Daraus wird weiterhin
kein erfolgreicher nativer Rollen-Spawn oder Produkt-End-to-End-Test abgeleitet.
