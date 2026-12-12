# Decision-Making-for-Real-World-Autonomous-Vehicles

Die [Conda-Einrichtung für Linux/CUDA und Apple Silicon](docs/ENVIRONMENTS.md)
beschreibt Installation, Programmstart und die Grenzen der aktuellen Modelladapter.

Die [RTX-5080-Modellübersicht](docs/RTX5080_MODELS.md) beschreibt direkte CUDA-Wrapper,
die neue `baseline_rtx5080.yaml`, alle YAML-Optionen und den separaten Modelldownload.

Das [projektbezogene Agentensystem](agents/README.md) verbindet Codeanalyse,
Änderungsberichte, Implementierung, Tests, Review und wissenschaftliche Recherche.
Der Hauptagent koordiniert konkrete Aufträge nach dem [Taskregister](agents/TASKS.md).

Die [Literaturrecherche zu lokalen VLMs, Szenenrepräsentation, Prompt-Aufbau und
Inferenzzeit](research/README.md) fasst den aktuellen Projektstand zusammen und
vergleicht verwandte Driving-, Robotik- und Effizienzarbeiten. Sie enthält
Primärquellen, eine Bestandsaufnahme vorhandener Ergebnisse und einen
Versuchsplan für die Forschungsarbeit (Stand: 11. November 2026).

Die [korrigierte zweite Recherche zu Jev und System-One-Entscheidungsmodellen](research/system_one/README.md)
prüft Modelle, Input, Output, Integration und mögliche Latenzgewinne. Sie enthält
einen konkreten Studienplan für 35 Edge Cases, acht Wochen, eine A6000 und das
vorhandene MacBook. Die frühere JEPA-Recherche bleibt als Hintergrund erhalten.

Die [Forschungs- und Paper-Roadmap](research/PAPER_ROADMAP.md) priorisiert mögliche
Publikationsthemen nach wissenschaftlicher Relevanz, Neuheitspotenzial und
Machbarkeit. Sie enthält Forschungsfragen, konkrete Experimente, einen
Acht-Wochen-Plan und die Anforderungen an einen reproduzierbaren Paper-Beitrag.
