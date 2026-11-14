# CONTROL-TIMELINE: Notebook-Erweiterung

Datum: 14.11.2026. Modus: implement. Nutzer beauftragt Klasse direkt in
`dev/dev_demo2.ipynb`. Hauptagent besitzt diese Notebook-Datei sowie diesen
Berichtsordner; Reviewer `timeline_review` liest Code und Befunde, schreibt
keine Produktivdateien. Vorhandene Notebook-Zellen und Outputs bleiben erhalten.

Ist: BagReader/load_scene lösen und dekodieren mehrteilige MCAPs. ScenePipeline
orchestriert Zustandsfrische, Triggergruppen und Replay-Timer. EpisodeManager
speichert bestätigte Episoden länger als die rohe TRUE-Bedingung; diese
Ereignisse sind deshalb kein geeigneter Ersatz für genaue Trigger-Aktivintervalle.
Die vorhandenen ScenePlotter zeichnen räumliche Situationen, keine Zeitachsen.

Ziel: eine Notebook-Klasse mit explizitem load(source, config_path=...) und
plot(sample_timestamps_ns=...) → Plotly Figure. Integer-Unix-Nanosekunden für
Sample-Eingaben, relative Sekunden für die gemeinsame Darstellungsachse.
Getrennte Kontroll- und Trigger-Anker-Zeilen, rote vertikale Samplemarken.
Konfiguration und Triggergruppen entsprechen der bestehenden Pipeline.

Umsetzung: BagReader, load_scene, SceneSource/TimeFrame, default_registry,
ScenePipeline, build_trigger_groups und format_event_time importieren.
Triggergruppen mit passivem Observer umschließen, echte evaluate-Ergebnisse
unverändert zurückgeben und vollständigen Replay konsumieren. Kein eigener
Triggeralgorithmus, keine Sample-Dateien oder Kamerabilder schreiben.
Mode-Auswertung bleibt in der neuen Notebook-Klasse; MANUAL hat Vorrang,
REMOTE ist eine getrennte Befehlsquelle, Übergänge/STOP/Unbekannt sichtbar.
Periodische Statusmeldungen altern aus; ereignisbasierte OperationModeState-
Meldungen bleiben bis zu einem expliziten Wechsel gültig. Fehlende
OperationMode-Daten beweisen keine autonome Planersteuerung.

Prüfungen: synthetische Moduswechsel, stale gaps, gleiche Zeitstempel,
fehlende Topics, Trigger-Ankerwechsel und UNKNOWN, Samplepräzision und
Bereichsvalidierung; realer Replay von countscen1.1 und zusätzliche
Kontrollmodi aus scene2.1 bei vertretbarer Laufzeit; Figure-Struktur,
Notebook-Zellenerhalt und unabhängiges Review. Keine Änderung der
bestehenden Pipeline-Schnittstellen oder Registrierungen.
