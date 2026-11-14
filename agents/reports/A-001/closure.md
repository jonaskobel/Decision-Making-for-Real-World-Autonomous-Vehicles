# A-001: Terminalstarter und vollständige Codex-Laufzeit

Stand: 12. November 2026. Status: `done`.

## Ursache

Die zuvor verwendete VS-Code-CLI meldete beim normalen Start „no complete local
package“. Versionsabfragen belegten nur die ausführbare Binary. Shell-Aliases
und Homebrew-Vorschläge lösten das eigentliche Paketproblem nicht.

## Umsetzung

- Offizielle vollständige CLI mit npm lokal unter `agents/.runtime/codex`
  installiert; Version `0.167.2`.
- `agents/.runtime/` einschließlich npm-Cache aus Git ausgeschlossen.
- Ausführbaren Starter `agents/run` ergänzt. Er liest explizite Taskblätter,
  übernimmt deren Modus und startet genau einen Codex-Koordinator.
- Bestehende Rollen und Anweisungen werden verwendet. Ein eigener Agenten-
  Frameworkprozess oder eine globale Shell-Konfiguration ist nicht nötig.
- Pro Lauf separater Ordner mit Live-Protokoll und Abschlussdatei.

## Prüfstand

- Vollständige lokale Paketinstallation und `--version`: erfolgreich.
- Echter kleiner Modellauftrag über die installierte CLI: Exit 0,
  Antwort `CODEX_RUNTIME_OK`.
- Erster Delegationstest mit `--ephemeral`: Agenten konnten keine gespeicherten
  Modellkontexte laden (`no rollout found`). Der Starter verwendet diesen
  kurzlebigen Sitzungsmodus nicht.
- Regulärer Delegationstest ohne `--ephemeral`: Exit 0, Abschlussantwort
  `NATIVE_AGENTS_OK`. In der zu diesem Test gespeicherten Sitzung wurden die
  tatsächlichen `spawn_agent`-Aufrufe mit `agent_type=code_analyst` und
  `agent_type=reviewer` sowie deren erfolgreiche `task_name`-Rückgaben geprüft.
  Ein bloßer erfolgreicher Prozess-Exit wurde nicht als Delegationsnachweis verwendet.
- `python -m unittest discover -s agents/tests -v`: zehn Tests bestanden unter
  Python 3.14. Derselbe Umfang bestand unter Apples Python 3.9.
- `./agents/run list`, `./agents/run --check` und
  `./agents/run T-001 --dry-run`: erfolgreich. Vorschau startet keinen Auftrag.
- `python agents/validate_setup.py`: erfolgreich; Drittanbieter-Dokumente im
  ignorierten Laufzeitverzeichnis werden nicht als Projektanweisungen geprüft.
- [Unabhängiges Review](review.md): keine offenen relevanten Findings.
- Produktivpipeline und Experimente unverändert; T-001 bleibt im Backlog.

Die echten Tests wurden mit gesonderter Ausführungsberechtigung ausgeführt,
weil die äußere Agenten-Sandbox den nativen In-Process-Client blockierte. Die
CLI selbst wurde dabei mit normaler Lese-/Workspace-Sandbox betrieben, nicht
mit ausgeschalteten Schutzmechanismen. Authentifizierungsinhalte wurden nicht
ausgegeben; persönliche Konfigurationen nicht geändert.

T-001 wurde dabei nicht implementiert. Sein eigener Umsetzungsstart erfolgt
gezielt durch `./agents/run T-001`.

## Bedienung

Im vorhandenen Projektordner:

```bash
./agents/run T-001
```

Nur planen: `./agents/run T-001 --plan`. Research: `./agents/run R-001`.
Der Aufruf läuft im Terminal und protokolliert nach Task-ID in einem neuen
Laufordner. Das Terminal offen lassen. Für einen frischen Checkout auf einem
anderen Rechner installiert `./agents/run setup` die CLI lokal mit vorhandenem
Node.js/npm. Die aktuelle lokale Installation ist bereits vorhanden.
