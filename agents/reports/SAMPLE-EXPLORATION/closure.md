# SAMPLE-EXPLORATION – Abschluss

15.11.2026. Auftrag umgesetzt: Explorationsnotebook für
`samples/samples_profile_mvp` unter `dev`, alle Visualisierungen mit Plotly Express.

## Ergebnis

- `dev/samples_profile_mvp_exploration.ipynb`: 30 Zellen, davon 18 Codezellen,
  vollständig ausgeführt und mit Ausgaben gespeichert; 22 interaktive Figuren.
- `dev/sample_exploration.py`: ausschließlich lesender Datenaufbau aus JSON,
  Manifesten, Kamerabildern und aktuellen Objektmarkern der Gesamtplot-HTMLs.
- 59 Samples, 1.489 darstellbare aktuelle Objektvorkommen, 1.079 ausgewählt,
  410 gefiltert; Abgleich aller ausgewählten Positionen und Abstände gegen JSON.
- 236 echte Prompttexte aus den vier bestehenden Baseline-Templates.
  Lokaler Qwen3.5-9B-Tokenizer, SHA256
  `87a7830d63fcf43bf241c3c5242e96e62dd3fdc29224ca26fed8ea333db72de4`.
  Gezählt werden Textinhalt-Tokens ohne Chat-Wrapper/Spezial- und Bildtokens.
- Datenbasierte Einordnung einschließlich Nullfeldern, Zeitbasen,
  Szenenabdeckung und Grenzen der LLM-Evaluation. Keine Modellinferenz.

## Tatsächliche Validierung

Vorhandene Umgebung `/opt/miniconda3/envs/dl/bin/python` verwendet
(pandas 3.0.5, Plotly 6.9.0, nbformat 5.11.0).

1. Vollständige Ausführung aller Codezellen in einer gemeinsamen IPython-Sitzung
   über `/tmp/execute_sample_notebook.py`; echte Tabellen-/Plotly-Ausgaben in das
   Notebook geschrieben. Letzter Lauf nach den letzten Änderungen erfolgreich.
2. `nbformat.validate` erfolgreich; alle 18 Codezellen haben Execution-Counts,
   keine gespeicherten Error-Ausgaben; genau 22 Plotly-MIME-Ausgaben.
3. Zusätzlich vollständige Ausführung aus Arbeitsverzeichnis `dev/` mit
   deaktivierter Tokenizer-Autowahl: 22 Figuren, Zeichenvergleich statt Tokens,
   sämtliche Tokenwerte fehlen ausdrücklich. Diese Prüfung änderte nicht die
   gespeicherten Notebookausgaben. Die spätere Ergänzung der datenbasierten
   Zusammenfassung wurde im abschließenden vollständigen Tokenizer-Lauf geprüft.
4. Alle 22 Figuren temporär lokal als PNG gerendert. Stichprobenartige optische
   Prüfung unter anderem von Objektbalken, Zonengeometrie, Zonen-/Missingness-
   Heatmaps, Promptvergleichen und Relevanzgründen. Zu lange Kombinationslabels
   verkürzt, gemeinsame Meterbereiche im XY-Plot gesetzt und überlappende
   Facettenbeschriftungen durch größere Abstände korrigiert. Geänderter
   Objektzählplot nach abschließender Vollausführung erneut gerendert und geprüft.
5. Unabhängiges Review: `review.md`. Gefundener Discovery-Fehler für
   `llm_runs`-Snapshots behoben und mit temporärer Fixture erfolgreich nachgeprüft.
   Weitere unabhängige Checks zu Parser, Nullsemantik, echten Counts und
   Notebook-Codezellen dort dokumentiert. Keine verbleibenden relevanten Findings.

Keine Änderung an der Pipeline oder an Sampledateien. Vorhandene Nutzeränderungen
außerhalb der neuen Dateien wurden erhalten. Keine breiten Pipeline-Tests nötig,
da der Auftrag nur neue Explorationsdateien ergänzt.

## Grenzen

HTML liefert darstellbare aktuelle Mittelpunkte und ist kein vollständiger
Rohdetektionsexport. Nicht ausgewählte Objekte haben keine rekonstruierte
vollständige Attributtabelle. Geometrische Nähe ist nicht gleich klassenabhängige
Näheauswahl; Mehrfachgründe sind keine Ground Truth. Die Interpretation von
fehlenden Schlüsselfeldern ist auf die jeweilige Entscheidungsaufgabe bezogen.
Texttokens, dHash, Dateipfadvergleich und Empfangsalter bleiben die explizit
benannten Messungen/Proxys. Antwortqualität, semantischer Filter-Recall,
multimodale Gesamttokens und Inferenzzeit erfordern weitere Referenzen/Messläufe.
