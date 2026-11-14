# Ablauf: vom Auftrag zum geprüften Ergebnis

## 1. Auftrag aufnehmen

Der Koordinator bestimmt aus dem aktuellen Nutzerauftrag den Modus:

| Modus | Ergebnis | Produktivcode |
|---|---|---|
| `plan` | Bestandsanalyse und konkreter Änderungsbericht | Wird nicht geändert. |
| `research` | Geprüfte Quellen und begründete Empfehlungen | Wird nicht geändert. |
| `implement` | Umsetzung des beauftragten Umfangs, Tests und Review | Nur zugewiesener Umfang. |

Die Auswahl einer Task-ID zusammen mit „umsetzen“ autorisiert deren klar
beschriebenen Umfang. „Analysiere T-001“ bleibt dagegen ein Planungsauftrag,
auch wenn die Aufgabe später eine Implementierung vorsieht. Ein Backlog ist
kein automatischer Ausführungsauftrag. Bei mehreren Aufgaben nennt der Nutzer
die gewünschte Menge oder das Ziel; der Koordinator arbeitet diese innerhalb
des autorisierten Umfangs ab.

Der Koordinator verwendet [TASK.md](templates/TASK.md) für neue größere
Aufgaben. Kleine Änderungen benötigen keine künstliche Dokumentationsmenge.
Eine Aufgabe darf nicht durch zusätzliche Recherche oder Refactoring
unbegrenzt anwachsen.

## 2. Status verwalten

`backlog → active → review → done`, bei einer konkreten fehlenden Voraussetzung
vorübergehend `blocked`. Nach Auflösung zurück zu `active`.

- `backlog`: erfasst, aktuell nicht gestartet.
- `active`: explizit beauftragter Umfang wird bearbeitet.
- `review`: Ergebnis liegt zur unabhängigen Prüfung vor.
- `blocked`: eine konkrete nötige Voraussetzung fehlt; Problem und nächster
  erforderlicher Schritt sind dokumentiert. Nicht bloß „schwierig“.
- `done`: die zum aktuellen Auftrag gehörenden Kriterien sind erfüllt und
  die Validierung ist dokumentiert.

Für einen reinen Analyseauftrag kann der Analyse-Report fertig sein, während
die größere Implementierungsaufgabe im Backlog bleibt. Ein fertiger Plan
bedeutet keine fertige Implementierung.

Nur der Koordinator aktualisiert [TASKS.md](TASKS.md) und das zentrale Taskblatt.
Unteragenten liefern Ergebnisse zurück. Reports referenzieren Task-ID, Datum
und untersuchten Stand, möglichst Git-HEAD und den relevanten uncommitteten Diff.

## 3. Rollen gezielt einsetzen

| Phase | Zuständigkeit | Ergebnis |
|---|---|---|
| Bestandsaufnahme | `code_analyst` | Codepfade, betroffene Schnittstellen, Änderungsbericht. |
| Wissenschaftlicher Kontext, falls relevant | `researcher` | Primärquellen, Abgrenzung, konkrete Empfehlung. |
| Technische Entscheidung | Hauptagent als `coordinator` | Begrenzter Plan, API und exklusive Dateizuständigkeiten. |
| Umsetzung | `implementer` | Kleine Änderungen entsprechend dem Auftrag. |
| Unabhängige Verhaltenstests | `test_engineer` | Zugewiesene Tests, tatsächliche Testbefehle und Ergebnisse. |
| Prüfung des fertigen Diffs | `reviewer` | Belegte Findings oder klar begrenztes positives Review. |
| Integration | Koordinator | Korrekturen, gezielte Nachprüfung, Abschlussbericht. |

Codeanalyse und Research können parallel erfolgen. Tests dürfen nach geklärter
Schnittstelle parallel zur Implementierung entstehen. Ein Review der fertigen
Änderung folgt nach deren Bereitstellung. Forschung wird nur eingeplant, wenn
sie eine konkrete offene Frage löst; nicht jede Codeänderung benötigt Paper.

Für bereits beauftragte Umsetzung nach dem Änderungsbericht fortfahren, ohne
eine neue Freigabeschleife zu erfinden. Wesentliche unautorisierte
Scope-Erweiterungen werden als neue Entscheidung sichtbar gemacht.

## 4. Unterauftrag und Dateibesitz

Jeder Auftrag an einen Unteragenten nennt kompakt:

```text
Task-ID und Rolle:
Ziel und Ausführungsmodus:
Relevante Dateien/Quellen:
Verbindliche Schnittstelle und Grenzen:
Exklusive Schreibdateien:
Erwarteter Bericht und Abschlusskriterien:
```

Beispiel für T-001 nach explizitem Umsetzungsauftrag:

- Implementierer: die im aktuellen Plan vereinbarten Produktivdateien.
- Testagent: ausschließlich die vereinbarten Testdateien.
- Reviewer: keine Produktiv-/Teständerungen, eigener Reviewbericht.
- Koordinator: Taskregister, Taskblatt und integrierter Abschluss.

Bei Konflikten meldet der Agent sie, statt fremde Änderungen zu überschreiben.
Unteragenten können weiter delegieren, teilen aber dasselbe Budget und die
übergeordnete Schreibzuständigkeit. Ein Teilauftrag darf keine Datei außerhalb
des zugewiesenen Umfangs freigeben.

## 5. Berichte aufbewahren

Unter `agents/reports/<task-id>/` nach Bedarf:

```text
change-report.md       Analyse und beabsichtigte Änderungen
research-report.md     gelesene Quellen und Empfehlungen
implementation.md      tatsächliche Umsetzung und Abweichungen
validation.md          ausgeführte Prüfungen und Ergebnisse
review.md              unabhängige Befunde
closure.md             integriertes Ergebnis, offene Punkte, nächste Schritte
```

Bei wiederholten Untersuchungen einen eigenen Unterordner, etwa ein
datumsspezifisches Thema, verwenden. Vorhandene Ergebnisse nicht als neuen
Lauf überschreiben. Der Koordinator hält den aktiven Bericht im Taskblatt
fest. Unverändert übernommene Ergebnisse mit ihrer Herkunft kennzeichnen.

## 6. Abschlusskriterien

- Der beauftragte Umfang ist erreicht; ein Plan behauptet keine Umsetzung.
- Verhaltensrelevante Änderungen haben passende Tests und unabhängiges Review.
- Gefundene wesentliche Probleme sind korrigiert oder ausdrücklich offen.
- Befehle und Ergebnisse sind echt; nicht ausgeführte Prüfungen sind benannt.
- Research enthält tatsächlich gelesene Primärquellen sowie eine Trennung von
  Befund und Empfehlung. Publikationsneuheit und Sicherheit nicht aus kleinen
  Stichproben behaupten.
- Der Koordinator berichtet Ergebnis und Grenzen verständlich und hält Status
  und Links aktuell.

Das System arbeitet während einer gestarteten Codex-Sitzung. Die Dateien sind
kein dauerhafter Hintergrunddienst, Zeitplaner oder automatisch laufender
Task-Executor. Neue Empfehlungen bleiben Vorschläge, bis sie Teil eines
konkreten Arbeitsauftrags werden.
