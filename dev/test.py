import numpy as np
import pandas as pd
import plotly.graph_objects as go

print("Generiere 1.000.000 Datenpunkte für 24 Stunden...")

# 1. 24h-Zeitstempel generieren
n_points = 1_000_000
timestamps = pd.date_range(
    start="2026-09-23 00:00:00", end="2026-09-23 23:59:59", periods=n_points
)

# 2. Sägezahn-Kurve berechnen (z.B. Anlagen-Taktung, Füllstände oder Zyklen)
# Alle 50.000 Zellen startet ein neuer Zyklus
sawtooth = (np.arange(n_points) % 50000) / 50000 * 100

# 3. Einzelne Zell-Messwerte (Scatter) mit Rauschen simulieren
cell_values = sawtooth + np.random.normal(0, 1.5, n_points)

# 4. Individuelle Toleranzbereiche für JEDEN einzelnen Punkt generieren
# (Asymmetrisch: Obere Grenze und untere Grenze weichen ab)
tolerance_upper = np.random.uniform(0.5, 4.0, n_points)
tolerance_lower = np.random.uniform(0.5, 3.0, n_points)

print("Erstelle das WebGL-Diagramm...")
fig = go.Figure()

# --- SPUR 1: Der Sägezahn-Prozess (Hintergrundlinie) ---
# Da eine Linie stetig ist, nutzen wir für den 24h-Überblick ein leichtes Downsampling (jeder 5. Punkt),
# um den Browser-Speicher beim initialen Laden zu schonen.
fig.add_trace(
    go.Scattergl(
        x=timestamps[::5],
        y=sawtooth[::5],
        mode="lines",
        name="Anlagen-Takt (Sägezahn)",
        line=dict(color="rgba(0, 120, 255, 0.8)", width=1.5),
    )
)

# --- SPUR 2: Die einzelnen Batteriezellen + Toleranzen (Scatter) ---
# WICHTIG: error_y wird dank Scattergl direkt über die Grafikkarte gerendert!
# Wir plotten jeden 10. Punkt (immer noch 100.000 sichtbare Punkte gleichzeitig auf dem Schirm)
fig.add_trace(
    go.Scattergl(
        x=timestamps[::10],
        y=cell_values[::10],
        mode="markers",
        name="Zell-ID Tracing",
        marker=dict(
            color="rgba(139, 0, 0, 0.5)",  # Dunkelrot mit Transparenz gegen "Overplotting"
            size=3,
        ),
        error_y=dict(
            type="data",
            array=tolerance_upper[::10],
            arrayminus=tolerance_lower[::10],
            visible=True,
            thickness=0.5,
            width=0,  # Keine Querbalken (Endkappen) spart 50% Renderzeit bei Linien!
            color="rgba(255, 0, 0, 0.15)",  # Transparente rote Fehlerbalken
        ),
    )
)

# Layout-Optimierungen für Zeitreihen
fig.update_layout(
    title="24h High-Performance Tracking & Tracing (Batteriezellfertigung)",
    xaxis_title="Uhrzeit (24 Stunden)",
    yaxis_title="Prozessparameter / Qualitätswert",
    template="plotly_white",
    hovermode="x unified",  # Zeigt alle Werte an, wenn man mit der Maus über die X-Achse fährt
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
)

print("Öffne Diagramm im Browser...")
fig.show()
