# Review: SCENE-LEGEND

Reviewer: `timeline_review`; Datum: 14.11.2026.
Basis: tatsächlicher Diff von `src/scene_pipeline/output/plots.py` und
`src/scene_pipeline/tests/test_plots.py` gegen HEAD. Zusätzlich gespeicherte
Notebook-Ausgaben gegen `/private/tmp/dev_demo{2,3}_before_legend.ipynb` geprüft.
Der Reviewer hat ausschließlich diesen Bericht geschrieben.

## Ergebnis

Keine offenen relevanten Findings im geprüften Umfang. Der neue abschließende
`configure_legend()`-Durchlauf verändert Legendensichtbarkeit und Gruppierung;
Fahrspurgeometrie, Kreuzungsgeometrie und Prognosen bleiben vollständig gezeichnet.
Einzelne historische Track-Legenden verschwinden, ihre Linien bleiben erhalten.
Aktuelle Objekt-IDs, Ego, Regionen, Ego-Historie, tatsächlich geplante Trajektorie
und besondere Objektfarben behalten ihre Einträge. Der kurze Legendeneintrag
`Ampel` ändert den ausdrücklich als Planer-Bezugspunkt bezeichneten Text im Plot
nicht. Der Annahmehinweis des Fallback-Korridors und die Unsicherheitsevidenz
bleiben verfügbar.

## Tatsächliche Prüfungen

- Produktionsdiff und vollständigen betroffenen Plotaufruf gelesen. Neue Tests
  gelesen, einschließlich beider Plotmodi, mehrfacher Marker, unterschiedlicher
  Prognosefarben, Objekt-ID-Zuordnung und Erhalt der Analysearrays.
- `PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python -m unittest
  src.scene_pipeline.tests.test_plots -v`: alle fünf Tests bestanden.
- `PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python
  /private/tmp/scene_legend_independent_review.py`: beide Modi bestanden. Eine
  zusätzliche Fixture enthält wiederholte Fahrspur-/Kreuzungsmarker, Prognosen,
  Unsicherheit, Planer-Ampelreferenz und `O1`–`O3`. Originalplotter aus HEAD und
  neuer Plotter erzeugen nach Herausnahme der beabsichtigten Legendeneigenschaften
  und Ampel-Namenskürzung exakt gleiche Traces und gleiches Layout. Geprüft sind
  insbesondere Koordinaten, Linien-/Markerstile, Farben, Hovertexte und Tracezahl.
  Die Kategorien haben je einen Eintrag; mehrfacher Helper-Aufruf ist idempotent.
- Beide gespeicherten räumlichen HTML-Figuren pro Notebook unabhängig aus den
  eingebetteten `Plotly.newPlot`-Daten gelesen: geometrische und stilistische
  Tracefelder sowie Layout bleiben exakt gleich, nur Legendeneigenschaften und
  die beabsichtigte Ampel-Namenskürzung ändern sich. Zellquellen, alle übrigen
  Zellen und obersten Notebook-Metadaten sind unverändert.

## Grenzen

Der Reviewer hat keine eigene Browser-Sichtprüfung durchgeführt. Die Prüfung
belegt Trace-/Legendendaten und Regressionserhalt, keine beliebigen Bildschirm-
oder Zoomkombinationen. Bestehende Nutzeränderungen in `scenes/scenes.yml` und
`profile_03.yml` gehören nicht zum geprüften Implementierungsdiff.

## Nachprüfung der angeforderten Kategorienbegrenzung

Den kleinen nachträglichen Diff in `configure_legend()` gelesen: Statt einer
Ausschlussliste lässt die Funktion nur die ausdrücklich gewünschten Kategorien,
Regionsbeschriftungen sowie sample-lokale `O`-Nummern zu. Damit verschwindet auch
der noch sichtbare unzugeordnete aktuelle Trackname aus der Legende. Seine
Geometrie und Hoverdaten bleiben erhalten; es werden keine neuen Objekt-IDs vergeben.

Den unabhängigen Vergleich gegen den Originalplotter in beiden Modi sowie die
fünf Plot-Tests erneut erfolgreich ausgeführt. Zusätzlich mit unvollständiger
ID-Map geprüft: Der aktuelle unzugeordnete Objektpolygon-Trace ist noch vorhanden
und besitzt Koordinaten, erscheint aber nicht in der Legende; `O1` und `O2`
bleiben sichtbar. Keine neuen relevanten Findings.

Die markerreiche tatsächliche Test-Figure als eigenständige HTML-Datei mit
inline eingebettetem Plotly exportiert:
`/private/tmp/scene_legend_fixture_preview.html`. Sie enthält 14 eindeutige
Legendeneinträge bei mehreren Fahrspur-/Kreuzungsmarkern, mehreren Prognosen,
Ampelbezug und `O1`–`O3`. Dies ist ein synthetischer fachlicher Testdatensatz,
keine zusätzlich gemessene Fahrszene. Export ist keine eigene Browser-Sichtprüfung.

## Abschließende Nachprüfung bereits geladener Notebook-Figuren

Die kleine Ergänzung der beiden `show-plots`-Zellen gelesen: Das Plotmodul wird
neu geladen und `configure_legend(figure)` vor dem bestehenden `figure.show()`
aufgerufen. Damit kann die Anzeigezelle vorhandene Figures aktualisieren, ohne
ROS-Replay oder Kernelneustart. Dies ist eine zusätzliche beabsichtigte Änderung
der Anzeigezellquelle gegenüber der früheren reinen Output-Aktualisierung.

**Behoben, mittel:** Eine zuvor durch die erste Allowlist-Fassung ausgeblendete
Ampel konnte im lebenden Kernel `showlegend=False` behalten. Nur den alten Namen
zu `Ampel` umzubenennen reichte wegen des folgenden False-Skips nicht aus. Die
finale Fassung behandelt alten und bereits normalisierten Ampelnamen und stellt
vor der Deduplizierung die Legendeneignung wieder her.

Tatsächliche Nachprüfung: Für beide Namen jeweils zwei bereits ausgeblendete
Ampel-Traces plus einen absichtlich legendlosen unbenannten Marker erzeugt.
Nach Anwendung erscheint genau ein Ampel-Eintrag; der Planer-Bezugspunkttext und
der unbenannte Marker bleiben unverändert. Erneutes Anwenden ist JSON-identisch.
Den unabhängigen Original-/Neuplot-Vergleich in beiden Modi sowie alle fünf
Plot-Tests erneut bestanden. Keine offenen relevanten Findings.

Der Koordinator berichtet zusätzlich die tatsächliche Safari-Sichtprüfung der
vom Nutzer stammenden gecachten Figure: 76 auf 21 eindeutige Legendeneinträge,
gewünschte Kategorien und `O1`–`O9`, keine Wiederholungen. Dies ist keine eigene
Browserprüfung des Reviewers.

## Nachprüfung der englischen Plotbeschriftungen

Geprüft: tatsächlicher englischer Produktionsdiff, Übersetzung bereits geladener
Figuren und aktualisierte Erwartungen/Cachetests in `test_plots.py`. Keine offenen
relevanten Findings. Die Darstellung erzeugt englische Kategorien, Titel,
Achsentitel, Hinweis- und Ampeltexte direkt. Der passive Übersetzer überträgt bei
alten Figures zusätzlich Namen, Legendengruppen (auch bei bereits verborgenen
Duplikaten), Text, Hovertext/-template, Annotationen und Titel. Objekt-IDs,
Koordinaten, Farben und Analysewerte werden nicht neu bestimmt.

Tatsächlich ausgeführt:

- `PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python
  /private/tmp/scene_legend_english_independent_review.py`: bestanden. Mit der
  vorherigen deutschen Produktionsfassung erzeugte markerreiche Figures werden
  nach Übersetzung exakt zu denselben vollständigen Figure-JSONs wie neu erzeugte
  englische Figures, jeweils in `all` und `relevant`. Das umfasst verborgene
  Prognose-/Fahrspurgruppen, Objekt-IDs, Planer-Ampelqualifikation und Layout.
  Gemischtsprachige Kategorien werden korrekt vereinigt; zuvor ausgeblendete
  Ampel-Caches erholen sich; erneute Anwendung ist idempotent.
- Die sieben aktualisierten Plot-Tests erneut erfolgreich ausgeführt und die
  zusätzlichen gemischtsprachigen/verborgenen Ampeltests gelesen.
- Den Bericht `english-preview-results.json` zur tatsächlichen Aktualisierung der
  gespeicherten Notebook-Figuren gelesen. Der Koordinator berichtet zusätzlich
  eine eigene Safari-Sichtprüfung der tatsächlichen gecachten Nutzerszene unter
  `/private/tmp/scene_legend_english_preview.html`: 21 englische Legendeneinträge,
  englischer Titel und Achsen, qualifizierter Planer-Ampelbezug, zwei kompakte
  Legendenzeilen und `O1`–`O9` ohne Duplikate. Dies ist nicht die eigene
  Screenshotprüfung des Reviewers. Ursprüngliche abgeschlossene Szenenexporte
  wurden laut Koordinator nicht überschrieben.
