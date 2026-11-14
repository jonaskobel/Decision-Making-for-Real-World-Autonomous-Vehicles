# Review: CONTROL-TIMELINE

Reviewer: `timeline_review`; Datum: 14.11.2026.
Basis: bestehender uncommitteter Arbeitsbaum; ausschließlich die neu eingefügten
Zellen 10–12 in `dev/dev_demo2.ipynb` gegen
`/private/tmp/dev_demo2_before_control_timeline.ipynb` geprüft. Der geprüfte
Klassenstand entspricht `/private/tmp/control_timeline_class.py`.
Keine Produktivdateien oder Tests durch den Reviewer verändert.

## Ergebnis

Keine offenen relevanten Findings im geprüften Umfang. Ein zunächst identifiziertes
Problem der Triggerfortschreibung am Aufnahmeende wurde korrigiert und nachgeprüft.

## Befund und Nachprüfung

- **Behoben, mittel:** `RosbagTimelinePlotter._trigger_intervals()` verlängerte den
  letzten TRUE-Zustand zunächst bis zum MCAP-Metadatenende, auch wenn das letzte
  ausgewählte Topic früher endete. Die Pipeline wertet Timer nur bis zum letzten
  ausgewählten Nachrichtenzeitpunkt aus; ein verbleibender Sensortail hätte daher
  fälschlich Aktivität gezeigt. `_observe_modes()` liefert jetzt einen expliziten,
  unregistrierten Uhr-Tick bei `end_ns - 1`, wenn dieser chronologisch nach dem
  letzten empfangenen Envelope liegt. Der Tick erfindet keine Geometrie und nutzt
  die vorhandenen Timer- und Datenfrischeprüfungen.
- Nachprüfung mit echtem `ScenePipeline.iter_from_messages`, den bestehenden
  `SyntheticExtractor`-/`recording`-Fixtures und 2,8 s Sensortail: TRUE endet bei
  10.8 s (nach letzter Beobachtung 10.2 s und bestehender Tick-/Frischelogik);
  anschließend UNKNOWN bis 13.0 s. Wenn eine tatsächliche Nachricht bereits am
  Ende liegt, entsteht kein rückwärts sortierter zusätzlicher Tick.
- `confirmation_timestamps_ns` ist dokumentiert als kamerunabhängige Replay-
  Bestätigung und wird im Beispiel nicht als tatsächlicher Sample-Export ausgegeben.

## Tatsächliche Prüfungen

1. Vorhandene Aufrufer und Verträge gelesen: `ScenePipeline`, `BagReader`,
   `load_scene`, `TriggerGroup`, `StoppedVehicleAheadTrigger`, `VehicleQueueTrigger`,
   `EpisodeManager`, `build_context`, Datentypen und Notebook-Aufrufzellen.
2. `PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python
   /private/tmp/timeline_independent_review.py`: bestanden. Prüft MANUAL-Vorrang,
   REMOTE, Teilautonomie, Übergangskennzeichnung, Ablauf periodischer Meldungen,
   Persistenz ereignisbasierter Zustände, Ankerwechsel A→B, UNKNOWN-Lücken,
   exakte relative Sampleposition, Ablehnung von Float/Bool/String und
   Zeitstempeln außerhalb des Fensters.
3. `PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python
   /private/tmp/timeline_review_tail.py`: bestanden; prüft den korrigierten
   End-Tick im bestehenden Replay sowie monotone Sortierung.
4. Notebook-JSON gegen unmittelbaren Vorher-Snapshot verglichen: sämtliche
   22 ursprünglichen Zellen sind unverändert in derselben Reihenfolge enthalten;
   nur drei neue Zellen eingefügt, Metadaten erhalten. Neue Codezellen 11 und 12
   kompilieren. Klassenzelle stimmt exakt mit dem geprüften Python-Artefakt überein.

## Grenzen

Die unabhängige Prüfung umfasst synthetische fachliche Fälle und den konkreten
Notebook-Diff, keine eigene optische Browserprüfung. Den vom Koordinator
berichteten Realbag-Lauf nicht selbst erneut ausgeführt. Vorbestehende fehlerhafte
oder unvollständige Notebook-Zellen sind keine Änderung dieses Auftrags.

## Nachprüfung des abschließenden Intervall-Merges

Den nachträglichen kleinen Diff in `_trigger_intervals()` gelesen: Ein initialer
UNKNOWN-Vorspann wird mit einem bereits unbekannten ersten Intervall vereinigt,
statt zwei benachbarte gleiche Zustände zu behalten. Keine Änderung der fachlichen
Zeitgrenzen oder der TRUE/FALSE/UNKNOWN-Bedeutung. Notebook-Klassenzelle stimmt
weiterhin exakt mit dem finalen Python-Artefakt überein.

Erneut tatsächlich ausgeführt und bestanden:

- `PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python
  agents/reports/CONTROL-TIMELINE/20261114/test_notebook_timeline.py`: alle sechs
  Tests erfolgreich; den neuen Test mit serialisierten zweiteiligen MCAPs,
  unselektiertem Sensortail, beschränktem Zeitfenster und Reload zusätzlich gelesen.
- Beide oben genannten unabhängigen synthetischen Review-Skripte: erfolgreich.

Keine neuen relevanten Findings.

## Nachprüfung der kompakten Darstellung

Geprüft: finale `_apply_layout()`-Fassung in `dev/dev_demo2.ipynb` und
`dev/dev_demo3.ipynb`. Zwei benannte, am oberen Plotrand verankerte Annotationen
ersetzen den nativen Titel; Zeilenhöhe, Kopfbereich und Legende erhalten getrennte
Pixelbereiche. Die fachlichen Intervall- und Zeitstempeldaten bleiben gleich.

**Behoben, mittel:** `fig.update_layout(annotations=filtered_annotations)` ersetzt
Plotly-Annotations nicht vollständig, sondern führt Einträge positionsweise
zusammen. Der Reviewer reproduzierte dadurch beim erneuten Anwenden sechs statt
vier Annotationen, darunter alte Titelannotation-Namen mit Sampletext. Korrigiert
ist die direkte Zuweisung `fig.layout.annotations = tuple(annotations)` vor dem
Layoutupdate. Danach werden die beiden Titelannotationen genau einmal ergänzt.

Tatsächlich ausgeführt:

- `PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python
  /private/tmp/timeline_layout_independent_review.py`: für beide Notebooks
  erfolgreich. Zweimaliges erneutes Anwenden erzeugt identisches Figure-JSON;
  Traces, tatsächliche Sample-Zeitstempel, rote Linien und Sampleannotationen sind
  erhalten. Beide Header-Namen sind genau einmal vorhanden, nativer Titel ist
  entfernt; die geschätzten Schriftgrenzen liegen innerhalb des oberen Rands.
- Die sechs fachlichen Tests in `test_notebook_timeline.py` erneut bestanden.

Keine offenen relevanten Findings. Der Reviewer hat keinen eigenen Screenshot
geprüft. Der Koordinator berichtet eine separate tatsächliche Sichtprüfung in
Safari bei 1512 CSS-Pixeln Fensterbreite: Titel und Aufnahmezeit vollständig,
kompakte Zeilen und getrennte Achsenbeschriftung/Legende. Schmale Notebookfenster
und sämtliche Schrift-/Zoomkombinationen sind durch diese Prüfung nicht abgedeckt.

## Review der zusätzlichen Ego-Geschwindigkeitszeile

Geprüft: finaler Speed-Diff beider Notebook-Klassenzellen gegen die unmittelbaren
Snapshots `/private/tmp/dev_demo{2,3}_before_speed.ipynb`. Keine offenen relevanten
Findings. Die passive Registry-Hülle reicht dieselben extrahierten Updates weiter;
Geschwindigkeit entsteht aus der XY-Norm der vorhandenen `ego.motion`-Daten in m/s,
nicht durch einen zusätzlichen Bag-Durchlauf oder erneute ROS-Dekodierung.

Tatsächlich ausgeführte unabhängige Prüfungen:

- `PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python
  /private/tmp/timeline_speed_independent_review.py`: beide Notebook-Klassen
  erfolgreich. Ein Extraktionsaufruf liefert dasselbe Update-Tupel weiter;
  `(3,4,100)` ergibt 5 m/s ohne Z-Anteil. Ungültige, veraltete und zukünftige
  Quellwerte erzeugen Lücken. Empfangs- und Messzeitlücken werden ausdrücklich mit
  `None` getrennt. Die relative X-Achse behält die ganzzahligen Zeitdifferenzen.
- Die aus den zurückgegebenen Achsendomänen und nutzbarer Figure-Höhe berechneten
  Geschwindigkeitsbereiche sind für 20, 60 und 75 CSS-Pixel genau entsprechend
  hoch; bestehende zwei Balkenzeilen behalten zusammen 50 Pixel. Mehr als 75,
  ungültige Werte und Bool werden zurückgewiesen. Beide Panels teilen X;
  Samplelinien verwenden `paper` von 0 bis 1 und behalten ihren exakten Zeitpunkt.
- Erneute Layoutanwendung ist JSON-identisch. Leere Speed-Daten werden als fehlend
  markiert. Ein selbst erzeugtes, tatsächlich serialisiertes MANUAL-MCAP wurde
  geladen: zuvor gesetzte Speed-Daten verschwinden beim Reload, statt in die neue
  Aufnahme überzugehen.
- `test_timeline_speed.py`: alle vier Tests bestanden; `test_notebook_timeline.py`:
  alle sechs bestehenden Tests bestanden. Beide Dateien tatsächlich gelesen.
- Gegen beide Vorher-Snapshots bleiben alle 22 anderen Zellen und die obersten
  Notebook-Metadaten erhalten. In den gespeicherten Plotly-Ausgaben sind sämtliche
  vorherigen Traces und Sample-Zeitstempel gleich; an den roten Linien ändert sich
  ausschließlich die beabsichtigte vertikale Referenz von `y domain` zu `paper`.

Der Koordinator berichtet zusätzliche echte Bag-Durchläufe (`countscen1.2`:
2899 Speed-Beobachtungen; `scene2.1`: 2208) sowie eine tatsächliche Sichtprüfung
von `/private/tmp/control_timeline_speed_preview.html` in Safari: Speed-Kurve im
60-CSS-Pixel-Bereich über drei Balkenzeilen, numerische m/s-Ticks, gemeinsame
Zeitachse, durchgehende rote Linie und unbeschnittene Titel/Legende. Dies ist die
Sichtprüfung des Koordinators, keine eigene Screenshotprüfung des Reviewers.
Die cm-Angabe bleibt eine nominelle Bildschirmumrechnung; Browserzoom und reale
Display-Pixeldichte bestimmen die physische Darstellung.
