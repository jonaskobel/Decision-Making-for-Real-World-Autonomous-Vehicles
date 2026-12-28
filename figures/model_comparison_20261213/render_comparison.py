"""Render horizontal latency boxplots against per-reference action recall."""

import csv
import json
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/model-comparison-matplotlib")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import to_rgb
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator
import numpy as np

OUTPUT = Path(__file__).resolve().parent
DATA = json.loads((OUTPUT / "plot_data.json").read_text())
ORDER = [
    "gemma4_26ba4b_gguf", "qwen4_35ba3b_gguf", "gemma4_e4b_cuda", "gemma4_12b_cuda",
    "internvl35_8b_cuda", "muse_glimmer30b_gguf", "mistral_small32_24b_gguf", "qwen35_9b_cuda",
    "qwen38_27b_gguf", "gemma4_e2b_cuda", "llava_onevision_7b_cuda", "internvl35_2b_cuda",
    "minicpm_v46_cuda", "ministral3_8b_cuda", "qwen35_2b_cuda", "internvl35_4b_cuda",
    "qwen35_4b_cuda", "ministral3_3b_cuda",
]
COLORS = ["#2D746B", "#8664C9", "#96C8BB", "#519C8C", "#B07D98", "#D3419F",
          "#A74B83", "#A996D6", "#604390", "#BCDCD3", "#7288A3", "#D2A6B7",
          "#527D8A", "#C184A4", "#C7BAE4", "#9A6E83", "#B4A0C9", "#DFABCA"]
MARKERS = ["o", "D", "s", "^", "v", "p", "h", "P", "*", "X", "8", "<", ">", "d", "H", "1", "2", "3"]
ACTIONS = ["WAIT", "CONTINUE_ROUTE", "STOP", "CONSIDER_PASSING_LEFT"]
STYLES = {m: (c, symbol) for m, c, symbol in zip(ORDER, COLORS, MARKERS)}

plt.rcParams.update({
    "font.family": "Nimbus Sans", "font.size": 11, "text.color": "#242424",
    "axes.labelcolor": "#303030", "axes.edgecolor": "#8B9098", "axes.linewidth": 1,
    "xtick.color": "#44464B", "ytick.color": "#44464B", "figure.facecolor": "white",
    "axes.facecolor": "white", "savefig.facecolor": "white", "svg.fonttype": "none",
    "pdf.fonttype": 42, "ps.fonttype": 42,
})


def darken(color):
    """Keep even pale symbols distinguishable against a white background."""
    return tuple(value * 0.72 for value in to_rgb(color))


def statistics(model_id, action):
    """Use all five measured times; count each identical repeated decision once."""
    rows = [r for r in DATA["rows"] if r["model_id"] == model_id and r["reference"] == action]
    if not rows:
        return None
    times = np.asarray([r["elapsed_s"] for r in rows])
    samples = {r["sample_id"] for r in rows}
    assert len(rows) == len(samples) * 5
    q1, median, q3 = np.percentile(times, [25, 50, 75])
    return {"model_id": model_id, "action": action, "samples": len(samples), "requests": len(rows),
            "accuracy": 100 * sum(r["correct"] for r in rows) / len(rows),
            "mean": float(np.mean(times)), "med": float(median), "q1": float(q1), "q3": float(q3),
            "whislo": float(times.min()), "whishi": float(times.max()), "fliers": []}


def legend_label(model_id):
    """Expose size, actual quantization and model-specific inference options."""
    model = DATA["models"][model_id]
    first = f"{model['name']} · {model['size']}"
    if model_id.endswith("_cuda"):
        second = model["quantization"] + " · SDPA · 5-Code-Decoding"
        third = "BF16-Vision/Head" if "NF4" in model["quantization"] else "16x-Downsampling"
        if "Think-Prefill" in model["tricks"]:
            third += " · Think-Prefill"
    else:
        second = model["quantization"] + " · JSON-Schema · Auto-Fit"
        third = "CPU/GPU-Auslagerung"
        if "Vision auf CPU" in model["tricks"]:
            third = "CPU-Vision"
        if "Final-Prefill" in model["tricks"]:
            third += " · Final-Prefill"
        if "Token-Tabelle" in model["tricks"]:
            third += " · zusätzliche Token-Tabelle"
        if model_id == "gemma4_26ba4b_gguf":
            third += " · MoE / QAT"
    return first + "\n" + second + "\n" + third


def legend_handles():
    """Use exactly one distinct symbol per model in every exported panel."""
    return [Line2D([], [], linestyle="None", marker=STYLES[m][1], markersize=8,
                   markerfacecolor=STYLES[m][0], markeredgecolor=darken(STYLES[m][0]),
                   label=legend_label(m)) for m in ORDER]


def panel(ax, action):
    """Place each horizontal latency distribution at its exact observed recall."""
    ax.set_xscale("log")
    ax.set_xlim(0.01, 40)
    ax.set_ylim(-5, 107)
    ax.xaxis.set_major_locator(FixedLocator([0.01, 0.03, 0.1, 0.3, 1, 3, 10, 30]))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:g}".replace(".", ",")))
    ax.yaxis.set_major_locator(FixedLocator([0, 25, 50, 75, 100]))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:.0f}%"))
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#EBECF0", linewidth=1)
    ax.set_axisbelow(True)
    ax.tick_params(length=4, width=0.8)
    ax.set_xlabel("Inferenzzeit (s, logarithmisch)", labelpad=9)
    ax.set_ylabel("Accuracy (%)", labelpad=7)
    sample_count = DATA["reference_counts"].get(action, 0)
    ax.set_title(action, loc="left", fontsize=14.5, fontweight="bold", pad=25)
    ax.text(0, 1.025, f"Text + Bild · {sample_count} gemeinsame Referenzfälle", transform=ax.transAxes,
            fontsize=10.5, color="#62666D", va="bottom")
    if sample_count == 0:
        ax.text(0.5, 0.58, "Noch keine gemeinsamen Ergebnisse", transform=ax.transAxes,
                ha="center", va="center", fontsize=16, color="#4B5159", fontweight="bold")
        ax.text(0.5, 0.40, "33 Passing-left-Referenzen im Gesamtdatensatz.\n"
                "Die großen Modelle haben diese Fälle noch nicht erreicht.\n"
                "Text-only-Läufe werden hier nicht beigemischt.", transform=ax.transAxes,
                ha="center", va="center", fontsize=11.5, color="#767B83", linespacing=1.6)
        return
    for model_id in reversed(ORDER):
        row = statistics(model_id, action)
        if row is None:
            continue
        color, marker = STYLES[model_id]
        edge = darken(color)
        ax.bxp([row], positions=[row["accuracy"]], widths=1.45, orientation="horizontal",
               patch_artist=True, showfliers=False, manage_ticks=False,
               boxprops={"facecolor": color + "33", "edgecolor": color, "linewidth": 1.25},
               whiskerprops={"color": color, "linewidth": 1.1, "alpha": 0.85},
               capprops={"color": color, "linewidth": 1.25},
               medianprops={"color": edge, "linewidth": 1.5}, zorder=2)
        ax.plot(row["mean"], row["accuracy"], marker=marker, linestyle="None", markersize=7.6,
                markerfacecolor=color, markeredgecolor=edge, markeredgewidth=0.95, zorder=4)


FOOTER = [
    "Symbol = Mittelwert · Box = 25.–75. Perzentil · Querstrich = Median · Whisker = Minimum–Maximum. Keine Verbindung zwischen Modellen.",
    "Accuracy = Trefferquote innerhalb der jeweiligen Referenzaktion (Recall). 189 identische Samples, je 5 Wiederholungen, Seed 42, Temperatur 0,2.",
    "Aufrufdauer inkl. Bildverarbeitung und Generierung; ohne Modellladen. LLaVA: 1 ungültiges Sample (5 kurze Fehlaufrufe), im Nenner enthalten.",
    "Größe = gespeicherte Parameter inkl. Bildmodule; Qwen4 inkl. 20,48B zusätzlicher Token-Tabelle. DQ = Double Quantization; BF16-Module bleiben unquantisiert.",
]


def export(fig, stem):
    """Save a readable raster preview and editable vector formats."""
    for suffix in ("png", "pdf", "svg"):
        fig.savefig(OUTPUT / f"{stem}.{suffix}", dpi=180, metadata={"Creator": "Matplotlib; local saved model runs"})


def main():
    """Create four individual panels and one combined, consistently styled figure."""
    assert len(ORDER) == len(set(MARKERS)) == 18
    assert set(ORDER) == set(DATA["models"])
    fig, axes = plt.subplots(2, 2, figsize=(20, 16))
    fig.subplots_adjust(left=0.065, right=0.97, bottom=0.115, top=0.64, wspace=0.16, hspace=0.38)
    fig.suptitle("Modellvergleich: Qualität und Inferenzzeit", x=0.5, y=0.985,
                 fontsize=23, fontweight="bold")
    fig.text(0.5, 0.958, "18 Modelle · 189 gemeinsame Text-plus-Bild-Samples · RTX 5080 (16 GB) · Stand: 13.12.2026",
             ha="center", fontsize=12, color="#5F646C")
    legend = fig.legend(handles=legend_handles(), loc="upper left", bbox_to_anchor=(0.065, 0.925, 0.905, 0),
               ncol=3, mode="expand", frameon=False, fontsize=9.0, handlelength=1.4,
               handletextpad=0.7, borderaxespad=0, columnspacing=1.5, labelspacing=0.9)
    for ax, action in zip(axes.flat, ACTIONS):
        panel(ax, action)
    for index, line in enumerate(FOOTER):
        fig.text(0.065, 0.068 - index * 0.015, line, fontsize=9.0, color="#646970")
    fig.canvas.draw()
    legend_box = legend.get_window_extent().transformed(fig.transFigure.inverted())
    assert 0 < legend_box.x0 < legend_box.x1 < 1 and 0.69 < legend_box.y0 < legend_box.y1 < 0.94
    panel_top = max(ax.get_tightbbox(fig.canvas.get_renderer()).transformed(fig.transFigure.inverted()).y1
                    for ax in axes[0])
    assert panel_top + 0.005 < legend_box.y0
    export(fig, "action_accuracy_latency")
    plt.close(fig)

    for action in ACTIONS:
        fig, ax = plt.subplots(figsize=(13.6, 12.5))
        fig.subplots_adjust(left=0.09, right=0.97, top=0.91, bottom=0.435)
        panel(ax, action)
        legend = fig.legend(handles=legend_handles(), loc="upper left", bbox_to_anchor=(0.06, 0.36, 0.91, 0),
                   ncol=3, mode="expand", frameon=False, fontsize=7.9, handlelength=1.2,
                   handletextpad=0.6, borderaxespad=0, columnspacing=1.1, labelspacing=0.7)
        for index, line in enumerate(FOOTER):
            fig.text(0.06, 0.075 - index * 0.013, line, fontsize=6.9, color="#646970")
        fig.canvas.draw()
        legend_box = legend.get_window_extent().transformed(fig.transFigure.inverted())
        assert 0 < legend_box.x0 < legend_box.x1 < 1 and 0.10 < legend_box.y0 < legend_box.y1 < 0.37
        export(fig, action.lower())
        plt.close(fig)

    rows = [statistics(model_id, action) for action in ACTIONS for model_id in ORDER]
    rows = [{k: v for k, v in row.items() if k != "fliers"} for row in rows if row is not None]
    with (OUTPUT / "plot_statistics.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Rendered four action panels, combined PNG/PDF/SVG; {len(rows)} observed distributions.")


if __name__ == "__main__":
    main()
