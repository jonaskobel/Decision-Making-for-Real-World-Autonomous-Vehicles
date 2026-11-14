# Projektkontext für Agenten

Stand: 12. November 2026. Ausgangspunkt für die Arbeit, keine unveränderliche
Spezifikation. Den aktuellen Nutzerauftrag und den Code als maßgebliche
Evidenz prüfen. Nur für die Aufgabe benötigte Detaildokumente nachladen.

## Ziel und Rahmen

- Studienarbeit zu semantischen Entscheidungen bei realen Driving-Edge-Cases;
  zusätzlich ist ein wissenschaftliches Paper angestrebt.
- Zum Planungsstand circa acht Wochen und circa 35 Fälle. Unabhängige
  Ereignisse, aktuelle Klassenverteilung und vorhandene Referenzen erst prüfen.
- Lokale Hardware: MacBook Pro M4 mit 16 GB gemeinsamem Speicher; maximal
  zusätzlich eine RTX A6000 mit 48 GB GPU-Speicher.
- Bestehende Codebasis modular halten. Kleine gezielte Änderungen sind
  wichtiger als ein neues Framework oder viele neue Abstraktionen.

## Tatsächlicher Datenfluss

ROS-/MCAP-Aufnahme → Extraktion → Zustand/Historie → Trigger/Episode →
SceneWindow → gemeinsame Relevanzanalyse → SampleData, Kamerabild und Plots →
Prompt-/Modellvergleich → Validierung.

- [ScenePipeline](../src/scene_pipeline/pipeline.py) erzeugt bestätigte Samples.
- [Analyse](../src/scene_pipeline/analysis/ego_path.py) selektiert Objekte und
  erzeugt `relevance.reasons` regelbasiert; das sind keine Stopursachenlabels.
- [Datentypen](../src/scene_pipeline/types.py) enthalten `SceneWindow`,
  `SampleData` und `LLMSample`.
- [LLM-Pipeline](../src/llm_pipeline/README.md) enthält versionierte Templates,
  Modellaufrufe und Schema-/Referenzvergleich.

## Fachliche Semantik erhalten

- `null` bedeutet unbekannt. Fehlende Daten sind keine Freigabe.
- `distance_m` ist die XY-Entfernung zwischen Referenzpunkten, kein Stoßfängerabstand.
- `forward > 0` liegt vor dem Ego; `left > 0` liegt links.
- Korridorüberlappung beweist keine Stopursache oder Manöverdurchführbarkeit.
- Prognosehorizont, beobachtete Historie, Trigger-Bestätigung und Modelllaufzeit
  sind unterschiedliche Zeitbegriffe.
- Ein `CONSIDER_*`-Manöver ist ein Kandidat für den Fahrplaner, keine Ausführung.
- IDs wie `O1` sind sample-lokal. Zeitliche Zuordnung benötigt die Track-ID-Map.
- Offline-Empfehlungsqualität ist keine gemessene Kollisionsrate im Regelkreis.

## Einstiegsquellen nach Bedarf

- [Coding Principles](CODING_PRINCIPLES.md)
- [Architektur](../docs/ARCHITEKTUR.md)
- [ScenePipeline-Dokumentation](../src/scene_pipeline/README.md)
- [Literaturrecherche](../research/README.md)
- [Jev-Recherche](../research/system_one/README.md): Jev ist nicht JEPA.
- [Paper-Roadmap](../research/PAPER_ROADMAP.md)
- [Timestamp-Plan](projects/TIMESTAMP_SAMPLING_PLAN.md): geplant, noch nicht
  allein durch Vorhandensein dieses Dokuments implementiert oder beauftragt.
