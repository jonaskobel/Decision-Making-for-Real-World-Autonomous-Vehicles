# Review und additive Integration

ROS-/MCAP-Lader, numerische Serien, Topic-Extractor, Kamera-Medienpfade,
Szenen-Loader, Modell-Adapter und relevante Entwicklungsnotebooks wurden
auf Integrationsstellen geprüft. Dies ist ein zweckbezogenes Review für
die Snapshot-Pipeline, kein vollständiges Safety-Audit.

## Befunde an unveränderten Vorarbeiten

- dev/llm_feature_extraction.py lädt Tracking-Features, bildet aber noch
  keinen fusionierten LLM-Snapshot. Wegen „alten Code nicht ändern“
  ergänzt ein neues Einstiegsskript diesen Ablauf.
- dev/critical_actors_step_by_step.ipynb ist die fachliche Basis für
  Marker-Matching/Korridorwahl. Die Fortführung trennt IO, Geometrie,
  Fusion, Qualität und Export in testbare Bausteine.
- In einer Actor-Schleife des alten Notebooks steht acors.append;
  ohne separate Definition kann diese Zelle mit NameError abbrechen.
- src/data_pipeline/snapshot.py enthält in get() einen freien Ausdruck
  base. Das unfertige Modul wird vom neuen Ablauf nicht importiert.
- TimeFrame.contains() und MCAP-Reader behandeln die obere Grenze
  unterschiedlich (inklusiv vs. exklusiv). Neu gilt explizit [start,end).
- TimeFrame benötigt pandas; diese Abhängigkeit ist in der vorhandenen
  Projektdeklaration nicht vollständig abgebildet. Notebook-Darstellung
  braucht zusätzlich matplotlib/IPython. In der geprüften dl-Umgebung
  sind diese vorhanden; keine Dependency-Datei wurde geändert.
- Modelle wurden weder geladen noch heruntergeladen; Inferenz ist nicht
  Teil dieser Extraktionsaufgabe.

## Ergänzungen

- src/data_pipeline/fusion.py: Schema, Zuordnung, Verlauf, Relevanz, JSON-Daten.
- src/data_pipeline/fusion_geometry.py: planare Footprint-/Pfad-Geometrie.
- src/data_pipeline/snapshot_fusion.py: existierende Extractor verwenden,
  Fenster laden, letztes RGB-Bild und neue Exporte.
- dev/llm_feature_extraction_snapshot.py: neuer CLI-Einstieg.
- dev/llm_feature_fusion_walkthrough.ipynb: Qualitätstabellen, Objektkarte,
  Zeitverläufe, Bild und Export.
- tests/test_snapshot_fusion.py: portable Unit-/MCAP-Integrationstests.
- docs/snapshot_fusion.md: Bedienung, Semantik, Grenzen.

Bei fehlender Karte, Referenzgeometrie, Framesynchronität oder eindeutiger
Zuordnung wird keine Sicherheit erfunden. Insbesondere ist eine ausbleibende
Planner-Markierung kein Nachweis fehlender Relevanz.

## Lokale Validierung

- Bestehende 34 Tests und 45 neue Tests: insgesamt 79 erfolgreich.
- Alle zehn Codezellen des neuen Notebooks ausgeführt; drei erzeugte
  Plots/Bilddarstellungen visuell geprüft. Notebook-Ausführung ohne
  Notebook-Server über die unveränderten Zellquellen, lediglich der
  Exportordner wurde für den Test in den Arbeitsbereich umgeleitet.
- Scene 2, Ende 2026-06-17 08:04:41.623580789+00:00, 5 s:
  28 aktuelle Tracks, 18 relevante Kandidaten. Kein nutzbarer Referenzpfad:
  Planner-Marker plus expliziter Nähe-Fallback. Letztes Frontbild etwa
  0,024 s alt. Drei akzeptierte Cruise-Planner-Zuordnungen.
- Scene 1, Ende 27,2 s nach Bag-Beginn, 5 s plus 20 s Vorlauf:
  vier aktuelle und vier relevante Tracks; Referenzkorridor vorhanden.
  Operation Mode 4 / Gate 1: keine autonome Blocker-Ursache behauptet.
  Letztes Frontbild etwa 0,081 s alt.
- Dies sind Funktions-/Plausibilitätstests, keine gelabelte Evaluation
  von Precision/Recall oder Sicherheitsnachweise.
