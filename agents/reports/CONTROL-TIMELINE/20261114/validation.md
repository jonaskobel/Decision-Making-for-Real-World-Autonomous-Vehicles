# Validierung und Abschluss

Datum: 14.11.2026. Task: CONTROL-TIMELINE.

## Ergebnis

In `dev/dev_demo2.ipynb`, nach dem bestehenden räumlichen Plot-Abschnitt,
wurden drei neue Zellen eingefügt (nullbasierte Indizes 10–12): Beschreibung,
`RosbagTimelinePlotter` und ausführbares Verwendungsbeispiel. Die Klasse
liest mit vorhandenen Komponenten vollständige MCAP-Szenen und zeichnet
Kontrollintervalle, pro vollständiger Track-ID beobachtete Triggeraktivität
sowie die übergebenen Sample-Zeitpunkte. STOP, Übergänge und unbekannte
Information bleiben zusätzlich sichtbar. Geladene Intervalle können ohne
erneuten Replay mit anderen Samplemarkierungen dargestellt werden.

Alle 22 zuvor vorhandenen Zellen einschließlich Outputs sowie sämtliche
Top-Level-Metadaten sind gegenüber dem Snapshot unmittelbar vor der Änderung
inhaltlich unverändert und in derselben Reihenfolge erhalten. Neue Zellen sind
absichtlich ohne gespeicherten Ausführungszustand; der Klassencode wurde separat
aus der tatsächlichen Notebook-Zelle ausgeführt. Der vollständige bestehende
Notebookablauf wurde nicht ausgeführt, unter anderem enthält er bereits die
unvollständige experimentelle Zelle `pipeline.sample_at(source=)`.

## Tatsächlich ausgeführte Prüfungen

```
PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python agents/reports/CONTROL-TIMELINE/20261114/test_notebook_timeline.py
```

Ergebnis: **6 Tests bestanden**. Abgesichert sind Moduspriorität, Teilautonomie,
Übergangsflag, periodische gegenüber ereignisbasierten Zuständen, Trackwechsel,
UNKNOWN, genaue Sample-Nanosekunden, rote Linien, Typ-/Bereichsvalidierung,
echte serialisierte mehrteilige MCAP-Fixtures, Auswertung eines sonst
unbeobachteten Sensortails, eingeschränktes Zeitfenster und erneutes Laden.

Während der Testentwicklung wurden ein ungeeigneter Path-Eingabetyp des
Fixture-Writers korrigiert und benachbarte initiale UNKNOWN-Intervalle
zusammengeführt. Der finale Lauf besteht vollständig.

Zusätzlich tatsächliche Aufnahmen gelesen, Ergebnisse in
[real-recording-results.json](real-recording-results.json):

- `countscen1.1`: vollständiger Replay einschließlich der vorhandenen
  Standardtrigger. MANUAL-Intervall exakt von 1757408439768664324 bis
  1757408447018657468 ns (+4.385619922 bis +11.635613066 s).
  Ein Trigger-Fahrzeug mit drei getrennten aktiven Abschnitten. Da diese
  jeweils unter der Bestätigungsdauer liegen, keine Replay-Bestätigungen.
- `scene2.1`: Statusstream durch denselben BagReader und dieselbe
  Mode-Auswertung gelesen; zwei REMOTE-Intervalle, kein MANUAL. Da die
  Darstellung den regelmäßig publizierten gate-OperationModeState verwendet,
  beginnen abgeschlossene REMOTE-Intervalle hier bei +12.506173233 bzw.
  +18.406381852 s. Diese Empfangszeiten unterscheiden sich erwartungsgemäß
  geringfügig von den System-Topic-Zeiten im früheren Analysebericht.
- Aus dem echten countscen1.1-Replay eine eigenständige Plotly-HTML-Datei
  erzeugt: `/private/tmp/control_timeline_countscen1_1.html`. Die beiden
  roten Prüfmarkierungen bei +5 und +13 s sind bewusst gewählte Testeingaben,
  keine Behauptung tatsächlich dort exportierter Samples.
- Figure-Struktur und Hover-Daten geprüft. **Keine optische Browserprüfung:**
  der Computer-Use-Browser meldete `The browser access host is unavailable`.
  Ein lokaler HTTP-Server ließ sich im Sandboxprofil nicht binden. Keine
  Bildschirmkontrolle als durchgeführt behauptet.
- JSON-Struktur und Syntax der beiden neuen Codezellen geprüft.

Unabhängiges Review mit eigenen Verhaltenstests und End-Tick-Prüfung:
[review.md](review.md), keine offenen relevanten Findings.

## Grenzen

Nur MANUAL weist direkte manuelle Fahrzeugkontrolle aus; REMOTE benennt die
externe Befehlsquelle und identifiziert weder Person noch Eingabegerät.
Bei fehlenden Betriebsmodustopics wird aus dem Fahrzeugstatus AUTONOMOUS keine
unbelegte autonome Befehlsquelle abgeleitet. Periodische Frische verwendet
MCAP-Empfangszeit, nicht einen womöglich historischen Zustandswechsel-stamp.

Triggerzeilen beziehen sich auf rohe Ergebnisse der konfigurierten Gruppen;
Samplebestätigung, Sichtbarkeit und Episoden-Rearm sind andere Begriffe.
`confirmation_timestamps_ns` enthält kamerunabhängige Bestätigungen des
Darstellungs-Replays; tatsächliche exportierte Samplezeiten sind ausdrücklich
an `plot(sample_timestamps_ns=...)` zu übergeben. Es werden keine Originalbags,
Samples oder bestehenden Produktivmodule verändert.

## Presentation update, 14.11.2026

At the user's request, translated all text in the three timeline cells into
English, including plot states, axes, legends, hover labels, errors, comments
and usage documentation. Set explicit horizontal-bar width to 0.28 category
units (previous default approximately 0.70), increased the row gap and reduced
the sample marker size to match. Other notebook cells remain unchanged.
Updated existing test expectations for the English labels; all six checks
passed again. A Figure smoke check additionally verified bar width, English
title/state labels and the retained red sample line. Rerun the class and plot
cells in a live notebook kernel to apply the update to an existing figure.

## Notebook copy correction, 14.11.2026

After the user reported no visible update, found an additional
`dev/dev_demo3.ipynb` containing the original German timeline cells. Compared
its three timeline sources against dev_demo2: differences were exclusively
the previously requested language and presentation changes. Applied those
changes to dev_demo3 while preserving every other cell.

Replayed actual countscen1.2 with profile_02 and the updated class. Read the
existing sample's decision_time_ns from its stored JSON output. Saved the
resulting English Plotly figure with width=0.28 and the actual sample marker
in the timeline example output of both dev_demo2 and dev_demo3. Verified the
saved Plotly payloads' title, bar width and sample shape. This updates the
stored display as well as the code; no unrelated notebook cells were executed.

## Compact-row layout correction, 14.11.2026

The user's 25 px row spacing exposed overlapping axis/legend text in the old
layout. Updated both notebook copies: plot() now accepts row_height_px=25,
and _apply_layout reserves 85 px for the header and 150 px for the footer
independently of row count. Moved recording start from the long x-axis title
into a title subtitle. Shortened the axis title and positioned the horizontal
legend 70 px below the plot rather than using a fixed paper fraction.

All six existing behavior checks pass. Verified the three-row case has a
75 px plot area, separate header/footer margins and unchanged red sample
markers. Updated both saved notebook figures by applying the same layout
helper; asserted all trace data and sample shapes are unchanged. All other
notebook cells remain unchanged. These are Figure structure checks; no new
optical browser verification is claimed.

## Visually verified compact layout, 14.11.2026

The next user screenshot exposed native Plotly multiline-title clipping at
the canvas top and excess whitespace. Replaced the native title with two named
paper annotations inside a 70 px header; kept 25 px row spacing. Moved the legend
to 50 px below the plot and used three fractional columns. The footer now scales
with the number of legend rows, rather than reserving a fixed 150 px.

Read and replayed real scene2.1 using profile_02; generated a three-row, nine-entry
legend preview with a deliberately chosen +8.5 s test marker, not an asserted
exported sample. Figure height is 265 px. Preview:
`/private/tmp/control_timeline_layout_review.html`.

**Actual visual inspection now completed:** although browser-host tabs remain
unavailable, native Safari was accessible through Computer Use. Opened the local
HTML in a new tab, confirmed the plot texts through accessibility state, and
inspected its screenshot. The complete title and recording start are visible;
the three compact rows, sample label, x-axis title and all nine legend entries
are separated without overlap at the desktop browser width (1512 CSS px).
This was a rendered visual check, performed by the primary agent.

Independent review found an additional repeated-layout issue: Plotly merges
annotation arrays in update_layout instead of replacing them. Corrected by
assigning fig.layout.annotations explicitly before adding named headers. Verified
that applying the helper twice gives identical Figure JSON, preserves sample
annotations and all original traces/shapes, and keeps exactly two header labels.
The fix does not change the once-rendered preview's visible geometry.

Updated the stored output in both notebook copies using the final helper;
all non-timeline cells remain unchanged. All six existing behavior checks pass.

## Ego speed strip, 14.11.2026

Implemented above the categorical bars in both notebooks. A passive registry
wrapper observes the SAME ego.motion updates forwarded unchanged to the existing
pipeline; no second ROS extraction, decoding or bag pass. Stores receipt/source
nanoseconds and planar XY velocity magnitude in m/s. Non-finite, stale or future-
stamped values become None, and receipt/source-time gaps break the curve.

Speed uses numeric yaxis2 and the SAME xaxis as control and trigger traces.
Domains derive from independent pixel budgets, so categorical rows retain25px
spacing. Default strip60CSSpx, configurable1..75CSSpx (nominally under2cm at96dpi;
physical size depends on zoom/display). A14px gap separates it from the bars.
Sample shapes explicitly span paper y0..1 across both panels. Empty speed input
shows 'No ego speed data' rather than an invented zero curve.

Validation commands (all pass):
```
PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python agents/reports/CONTROL-TIMELINE/20261114/test_notebook_timeline.py
PYTHONPATH=src /opt/miniconda3/envs/dl/bin/python agents/reports/CONTROL-TIMELINE/20261114/test_timeline_speed.py
```
Six previous plus four targeted checks cover speed norm (3,4,90)=>5m/s, invalid/
stale/future values, measurement and receipt gaps, shared receipt-time axis,
height/domains, whole-figure sample lines, missing data, observer forwarding and
load reset. Test-development fixture errors were corrected: the base registry
rebuilds the update tuple but preserves each update, and mocked iter_messages
must be a generator supporting close(), like the actual BagReader.

Actual loads with profile_02:
- countscen1.2:2899speed observations, range0..7.9268340636157895m/s.
- scene2.1:2208speed observations, range0..13.980453433733512m/s.
Details: speed-real-results.json. Stored countscen1.2 example outputs in both
notebooks regenerated using the existing actual sample timestamp. All other
notebook cells/top-level metadata preserved. Independent review confirms prior
bar traces, sample x positions and metadata unchanged.

Actual visual QA by the primary agent through native Safari/CUA: opened
/private/tmp/control_timeline_speed_preview.html and inspected the screenshot.
The real scene2.1 plot has a small numeric speed strip above three bar rows,
common time alignment, S1 line spanning both panels, and unclipped header/legend.
The +8.5s marker in this layout preview is a test marker, not a new assertion
about sample export. Reviewed screenshot at desktop browser width; no overlapping
text. Independent review completed with no open relevant findings.
