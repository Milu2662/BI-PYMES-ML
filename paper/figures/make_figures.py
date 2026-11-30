"""Genera las figuras del artículo a partir de las cifras oficiales.

Uso:
    python paper/figures/make_figures.py
Salida: paper/figures/es/*.pdf|png y paper/figures/en/*.pdf|png
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src import official_results as off  # noqa: E402

C = {"IF": "#257de0", "LOF": "#f47230", "Z": "#00b894", "rand": "#9a9a9a"}
HATCH = {"IF": "", "LOF": "////", "Z": "....", "rand": ""}
INK, INK2, GRID = "#1f2933", "#5b6573", "#e3e7ec"

plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Liberation Serif", "Times New Roman", "DejaVu Serif"],
    "font.size": 8, "axes.titlesize": 8.5, "axes.labelsize": 8, "xtick.labelsize": 7.5, "ytick.labelsize": 7.5,
    "legend.fontsize": 7.2, "axes.edgecolor": "#8a929c", "axes.linewidth": 0.6, "axes.labelcolor": INK,
    "xtick.color": INK2, "ytick.color": INK2, "text.color": INK, "hatch.linewidth": 0.6, "hatch.color": "white",
    "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.dpi": 400,
})

TXT = {
    "es": {
        "prec": "Precisión", "rec": "Exhaustividad", "f1": "F1", "rand": "F1 al azar (0,030)", "val": "Valor",
        "methods": ["Isolation\nForest", "LOF", "Z modificado\n(MAD)"],
        "kpis": [k for k in off.KPI_SENSITIVITY.kpi_es], "chg": "Cambio al excluir las facturas marcadas (%)",
        "flag_t": "(a) Facturas marcadas (n = 53.628)", "flag_y": "Facturas marcadas",
        "types": ["Solo\nproductos", "Mixta", "Solo códigos\nespeciales"], "comp_t": "(b) Tasa de alerta de IF por tipo",
        "base": "Modelo base (9 var.)", "enr": "Modelo enriquecido (16 var.)", "rate": "Facturas marcadas (%)",
        "dims": ["Completitud\n(40 %)", "Unicidad\n(30 %)", "Validez\n(30 %)"], "dim_t": "(a) Dimensiones de calidad",
        "idx_t": "(b) Índice de calidad observada", "idx": "Índice", "pts": "Puntos aportados", "lost": "Puntos perdidos",
        "dec": ",",
    },
    "en": {
        "prec": "Precision", "rec": "Recall", "f1": "F1", "rand": "Random F1 (0.030)", "val": "Value",
        "methods": ["Isolation\nForest", "LOF", "Modified\nz-score (MAD)"],
        "kpis": ["Recorded revenue", "Total quantity", "Mean unit price", "Transaction lines",
                 "Cancellation lines", "Invoices", "Customers"], "chg": "Change after excluding flagged invoices (%)",
        "flag_t": "(a) Flagged invoices (n = 53,628)", "flag_y": "Flagged invoices",
        "types": ["Products\nonly", "Mixed", "Special codes\nonly"], "comp_t": "(b) IF alert rate by invoice type",
        "base": "Base model (9 feat.)", "enr": "Enriched model (16 feat.)", "rate": "Flagged invoices (%)",
        "dims": ["Completeness\n(40%)", "Uniqueness\n(30%)", "Validity\n(30%)"], "dim_t": "(a) Quality dimensions",
        "idx_t": "(b) Observed quality index", "idx": "Index", "pts": "Points contributed", "lost": "Points lost",
        "dec": ".",
    },
}


def num(x, d, lang):
    s = f"{x:,.{d}f}"
    if lang == "es":
        s = s.replace(",", "X").replace(".", ",").replace("X", ".")
    return s


def style(ax, ygrid=True):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    if ygrid:
        ax.yaxis.grid(True, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)


def save(fig, out, name):
    fig.savefig(out / f"{name}.pdf", bbox_inches="tight", pad_inches=0.02)
    fig.savefig(out / f"{name}.png", bbox_inches="tight", pad_inches=0.02, dpi=400)
    plt.close(fig)


def fig_metrics(lang, out):
    t = TXT[lang]
    s = off.SYNTHETIC.set_index("method").loc[["Isolation Forest", "LOF", "Z modificado (MAD)"]]
    x = np.arange(3); w = 0.25
    fig, ax = plt.subplots(figsize=(3.45, 2.25))
    shades = [("precision", t["prec"], "#9dc8f7", ""), ("recall", t["rec"], "#338ced", "////"), ("f1", t["f1"], "#0e3d7e", "")]
    for i, (col, lab, colr, h) in enumerate(shades):
        bars = ax.bar(x + (i - 1) * w, s[col], w * 0.92, label=lab, color=colr, hatch=h, edgecolor="white", linewidth=0.4)
        for b_, v in zip(bars, s[col]):
            ax.text(b_.get_x() + b_.get_width() / 2, v + 0.015, num(v, 3, lang), ha="center", va="bottom", fontsize=6.2,
                    color=INK2, rotation=90)
    ax.axhline(0.030, ls="--", lw=0.8, color=INK2)
    ax.text(-0.42, 0.05, t["rand"], ha="left", fontsize=6.5, color=INK2)
    ax.set_xticks(x, t["methods"]); ax.set_ylim(0, 1.0); ax.set_ylabel(t["val"])
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: num(v, 1, lang)))
    ax.legend(ncol=3, frameon=False, loc="upper left", bbox_to_anchor=(0, 1.12), handlelength=1.2, columnspacing=1)
    style(ax)
    save(fig, out, "fig_metricas_sinteticas" if lang == "es" else "fig_synthetic_metrics")


def fig_kpi(lang, out):
    t = TXT[lang]
    k = off.KPI_SENSITIVITY
    y = np.arange(len(k)); h = 0.26
    fig, ax = plt.subplots(figsize=(3.45, 3.0))
    for i, (col, key, lab) in enumerate([("Isolation Forest", "IF", "Isolation Forest"), ("LOF", "LOF", "LOF"),
                                         ("Z modificado", "Z", t["methods"][2].replace("\n", " "))]):
        bars = ax.barh(y + (i - 1) * h, k[col], h * 0.92, color=C[key], hatch=HATCH[key], edgecolor="white", lw=0.4, label=lab)
        for b_, v in zip(bars, k[col]):
            ax.text(v + 0.8, b_.get_y() + b_.get_height() / 2, num(v, 1, lang), va="center", fontsize=5.8, color=INK2)
    ax.set_yticks(y, t["kpis"]); ax.invert_yaxis(); ax.set_xlim(0, 72)
    ax.set_xlabel(t["chg"])
    ax.xaxis.grid(True, color=GRID, lw=0.6); ax.set_axisbelow(True)
    for s_ in ("top", "right"):
        ax.spines[s_].set_visible(False)
    ax.legend(ncol=3, frameon=False, loc="lower left", bbox_to_anchor=(-0.32, 1.0), handlelength=1.2, columnspacing=0.9)
    save(fig, out, "fig_sensibilidad_kpi" if lang == "es" else "fig_kpi_sensitivity")


def fig_flags(lang, out):
    t = TXT[lang]
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.1, 2.2), gridspec_kw={"width_ratios": [1, 1.25], "wspace": 0.28})
    vals = [off.FULL_DATASET["if_flagged"], off.FULL_DATASET["lof_flagged"], off.FULL_DATASET["mad_flagged"]]
    bars = a.bar(range(3), vals, 0.6, color=[C["IF"], C["LOF"], C["Z"]], hatch=[HATCH["IF"], HATCH["LOF"], HATCH["Z"]],
                 edgecolor="white", lw=0.4)
    pct = [v / off.QUALITY["invoices"] * 100 for v in vals]
    for b_, v, p in zip(bars, vals, pct):
        a.text(b_.get_x() + b_.get_width() / 2, v + 300, f"{num(v, 0, lang)}\n({num(p, 1, lang)} %)", ha="center",
               va="bottom", fontsize=6.6, color=INK)
    a.set_xticks(range(3), t["methods"]); a.set_ylim(0, 26000); a.set_ylabel(t["flag_y"]); a.set_title(t["flag_t"])
    a.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: num(v, 0, lang)))
    style(a)
    comp = off.COMPOSITION
    x = np.arange(3); w = 0.36
    b1 = b.bar(x - w / 2, comp["base_pct"], w * 0.95, color="#9dc8f7", edgecolor="white", label=t["base"])
    b2 = b.bar(x + w / 2, comp["enriquecido_pct"], w * 0.95, color="#0e3d7e", hatch="////", edgecolor="white", lw=0.4,
               label=t["enr"])
    for bars_ in (b1, b2):
        for b_ in bars_:
            v = b_.get_height()
            b.text(b_.get_x() + b_.get_width() / 2, v + 1.5, num(v, 1, lang), ha="center", fontsize=6.6, color=INK)
    b.set_xticks(x, [f"{tt}\n(n = {num(n, 0, lang)})" for tt, n in zip(t["types"], comp["facturas"])])
    b.set_ylim(0, 105); b.set_ylabel(t["rate"]); b.set_title(t["comp_t"])
    b.legend(frameon=False, loc="upper left")
    style(b)
    save(fig, out, "fig_facturas_marcadas" if lang == "es" else "fig_flagged_invoices")


def fig_quality(lang, out):
    t = TXT[lang]
    q = off.QUALITY
    fig, (a, b) = plt.subplots(1, 2, figsize=(3.45, 2.0), gridspec_kw={"width_ratios": [1.45, 1], "wspace": 0.55})
    vals = [q["completeness"], q["uniqueness"], q["validity"]]
    bars = a.bar(range(3), [v * 100 for v in vals], 0.6, color="#338ced", edgecolor="white")
    for b_, v in zip(bars, vals):
        a.text(b_.get_x() + b_.get_width() / 2, v * 100 + 0.12, num(v, 3, lang), ha="center", fontsize=6.6)
    a.set_ylim(96, 100.6); a.set_xticks(range(3), t["dims"], fontsize=6.4); a.set_ylabel("%"); a.set_title(t["dim_t"])
    a.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: num(v, 0, lang)))
    style(a)
    contrib = [40 * q["completeness"], 30 * q["uniqueness"], 30 * q["validity"]]
    bottom = 0
    cols = ["#0e3d7e", "#338ced", "#9dc8f7"]
    for c_, colr, lab in zip(contrib, cols, [d.split("\n")[0] for d in t["dims"]]):
        b.bar(0, c_, 0.55, bottom=bottom, color=colr, edgecolor="white", lw=0.6, label=lab)
        b.text(0, bottom + c_ / 2, num(c_, 2, lang), ha="center", va="center", fontsize=6.3, color="white")
        bottom += c_
    b.bar(0, 100 - bottom, 0.55, bottom=bottom, color="#f47230", edgecolor="white", lw=0.6)
    b.text(0.42, 100 - (100 - bottom) / 2, f"{t['lost']}: {num(100 - bottom, 1, lang)}", va="center", fontsize=6, color=INK2)
    b.text(0, 103, f"{t['idx']}: {num(q['quality_index'], 1, lang)}", ha="center", fontsize=7.2, fontweight="bold")
    b.set_xlim(-0.5, 0.5); b.set_ylim(0, 110); b.set_xticks([]); b.set_ylabel(t["pts"]); b.set_title(t["idx_t"])
    style(b)
    save(fig, out, "fig_calidad" if lang == "es" else "fig_quality")


def main():
    for lang in ("es", "en"):
        out = Path(__file__).resolve().parent / lang
        out.mkdir(parents=True, exist_ok=True)
        fig_metrics(lang, out); fig_kpi(lang, out); fig_flags(lang, out); fig_quality(lang, out)
        print("figuras listas en", out)


if __name__ == "__main__":
    main()
