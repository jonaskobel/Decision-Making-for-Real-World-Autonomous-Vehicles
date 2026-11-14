# Gespeicherter ursprünglicher Timestamp-Auftrag

Der folgende Text wurde aus der bisherigen `agents/TASKS.md` unverändert
übernommen. Er dokumentiert den ursprünglichen Entwurf und startet keine Arbeit.
Aktueller Task: [T-001](T-001.md). Aktueller Plan:
[TIMESTAMP_SAMPLING_PLAN.md](TIMESTAMP_SAMPLING_PLAN.md).
Die historischen Pfadangaben im folgenden Originaltext stammen aus der Zeit
vor dem Verschieben in `agents/`.

```text
Setze docs/TIMESTAMP_SAMPLING_PLAN.md um.

Übernimm die Rolle des koordinierenden Hauptagenten.
Nutze Unteragenten für klar abgegrenzte Teilaufgaben:

1. Implementierung:
   Ergänze die geplante Zeitpunkt-Sample-Erzeugung.
   Halte Änderungen klein und beachte CODING_PRINCIPLES.md.

2. Tests:
   Erstelle gezielte Tests für Zeitgrenzen, fehlende Kamerabilder
   und die Isolation eines pausierten Trigger-Iterators.
   Bearbeite ausschließlich Testdateien.

3. Review:
   Prüfe die fertigen Änderungen auf Fehler, unnötige Komplexität
   und Abweichungen vom Plan. Verändere selbst keine Dateien.

Lege zuerst die gemeinsame Schnittstelle fest.
Implementierung und Tests dürfen danach parallel arbeiten.

Unteragenten dürfen bei Bedarf weitere Unteragenten starten.
Halte insgesamt höchstens drei Unteragenten gleichzeitig aktiv.
Weise jeder bearbeiteten Datei genau einen verantwortlichen Agenten zu.

Führe die Ergebnisse zusammen, behebe gefundene Probleme
und führe die relevanten Tests aus.
```

