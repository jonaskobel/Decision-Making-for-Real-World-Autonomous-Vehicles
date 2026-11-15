# Sample-Exploration – begrenzter Umsetzungsplan

Auftrag vom 15.11.2026: Explorationsnotebook unter `dev` für
`samples/samples_profile_mvp`, Visualisierung mit Plotly Express und fachliche
Einordnung der Eignung für spätere LLM-Vergleiche.

- Neue Dateien: `dev/samples_profile_mvp_exploration.ipynb` und ein kleiner
  Datenleser `dev/sample_exploration.py`. Keine Änderung an Pipeline oder Samples.
- Der Datenleser rekonstruiert aktuelle darstellbare Objekte aus den gespeicherten
  Plotly-HTML-Dateien; relevante Objekte werden gegen JSON abgeglichen.
- Notebook: Objektzahlen, Filteranteile nach Distanz/Zonenkombination,
  Ego-Koordinaten, Klassen/Relevanzgründe, fehlende Entscheidungsfelder,
  Kamera-/Kanalalter, echte Prompttexte der bestehenden Templates und deren
  Größe, Verteilung je Split und Prüfung auf exakte Duplikate/Quellüberschneidung.
- Tokenzählung ausschließlich mit optionalem lokal vorhandenem Tokenizer;
  Texttokens ausdrücklich von Chat-/Bildtokens und Laufzeitmessungen trennen.
- Eignung anhand der beobachteten Daten einordnen. Keine erfundene LLM-Accuracy,
  semantische Filtergüte, Sichtbarkeit oder Laufzeit aus Proxymerkmalen ableiten.
- Verifikation: vollständige Notebook-Ausführung, Datenabgleiche und unabhängiges
  Review des neuen Datenlesers sowie der Notebook-Zellen. Wissenschaftliche
  Grenzen und tatsächlich ausgeführte Prüfungen im Abschlussbericht festhalten.

Dateibesitz: Implementierer nur Datenleser; Hauptagent Notebook und integrierte
Berichte. Bestehende uncommittete Nutzeränderungen bleiben erhalten.
