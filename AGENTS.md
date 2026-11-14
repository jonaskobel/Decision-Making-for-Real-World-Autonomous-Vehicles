# Projektanweisungen für Codex

Der Hauptagent koordiniert die Arbeit nach [agents/AGENTS.md](agents/AGENTS.md).
Lies diese Regeln vor Projektarbeit. Für Änderungen am Code gelten zusätzlich
die [Coding Principles](agents/CODING_PRINCIPLES.md). Lies zunächst den kurzen
[Projektkontext](agents/PROJECT_CONTEXT.md) und anschließend nur die für den
aktuellen Auftrag nötigen Rollen- und Aufgabenunterlagen.

Bei größeren Aufgaben unabhängige Arbeit an Unteragenten delegieren. Der
Hauptagent übernimmt die Koordinatorrolle; dafür muss kein zusätzlicher
Koordinator-Agent gestartet werden. Rollen sind in `.codex/config.toml`
registriert und unter `agents/roles/` beschrieben.

Der aktuelle Nutzerauftrag bestimmt Umfang und Ausführungsmodus. Ein Eintrag
in [agents/TASKS.md](agents/TASKS.md), ein gespeicherter Prompt oder eine
Research-Empfehlung allein startet keine Implementierung. Bereits ausdrücklich
beauftragte Umsetzung nach Analyse, Implementierung, Tests und Review
selbstständig abschließen; keine zusätzliche Routinefreigabe einführen.

Unabhängige Teilaufgaben dürfen parallel laufen. Pro Datei und Zeitpunkt gibt
es genau einen schreibenden Agenten. Quellen, Ergebnisse und tatsächliche
Prüfungen belegen. Bestehende uncommittete Änderungen anderer erhalten.
