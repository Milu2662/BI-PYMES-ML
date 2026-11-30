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

# Escala de grises: negro, grises y tramas para distinguir series sin depender del color.
G = {"IF": "#1a1a1a", "LOF": "#7a7a7a", "Z": "#c4c4c4", "rand": "#000000"}
HATCH = {"IF": "", "LOF": "////", "Z": "...."}
INK, GRID = "#000000", "#dddddd"

plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Liberation Serif", "Times New Roman", "DejaVu Serif"],
    "font.size": 8.5, "axes.labelsize": 8.5, "xtick.labelsize": 8, "ytick.labelsize": 8,
    "legend.fontsize": 8, "axes.edgecolor": INK, "axes.linewidth": 0.6, "axes.labelcolor": INK,
    "xtick.color": INK, "ytick.color": INK, "text.color": INK, "hatch.linewidth": 0.5, "hatch.color": "#000000",
    "xtick.major.width": 0.6, "ytick.major.width": 0.6,
    "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.dpi": 400,
})
COL_W, TEXT_W = 3.45, 7.0  # ancho de columna y de página IEEE en pulgadas (las figuras se insertan sin reescalar)


def panel(ax, letter):
    """Letra del panel debajo del eje, en negro; el título va en el pie de figura del artículo."""
    ax.text(0.5, -0.27, letter, transform=ax.transAxes, ha="center", va="top", fontsize=8.5)


TXT = {
    "es": {
        "prec": "Precisión", "rec": "Exhaustividad", "f1": "F1", "rand": "F1 al azar (0,030)", "val": "Valor",
        "methods": ["Isolation\nForest", "LOF", "Z modificado\n(MAD)"],
        "kpis": [k for k in off.KPI_SENSITIVITY.kpi_es], "chg": "Cambio al excluir las facturas marcadas (%)",
        "flag_t": "(a) Facturas marcadas (n = 53.628)", "flag_y": "Facturas marcadas",
        "types": ["Solo\nproductos", "Mixta", "Solo códigos\nespeciales"], "comp_t": "(b) Tasa de alerta de IF por tipo",
        "base": "Modelo base (9 var.)", "enr": "Modelo enriquecido (16 var.)", "rate": "Facturas marcadas (%)",
        "dims": ["Completitud\n(40 %)", "Unicidad\n(30 %)", "Validez\n(30 %)"], "dim_t": "(a) Dimensiones de calidad",
        "idx_t": "(b) Índice de calidad observada", "idx": "Índice", "pts": "Puntos aportados", "lost": "Perdidos",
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
        "idx_t": "(b) Observed quality index", "idx": "Index", "pts": "Points contributed", "lost": "Lost",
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
        ax.yaxis.grid(True, color=GRID, linewidth=0.5)
    ax.set_axisbelow(True)


def save(fig, out, name):
    fig.savefig(out / f"{name}.pdf", bbox_inches="tight", pad_inches=0.02)
    fig.savefig(out / f"{name}.png", bbox_inches="tight", pad_inches=0.02, dpi=400)
    plt.close(fig)


def bar_kw(key):
    return dict(color=G[key], hatch=HATCH.get(key, ""), edgecolor="#000000", linewidth=0.5)


def fig_metrics(lang, out):
    t = TXT[lang]
    s = off.SYNTHETIC.set_index("method").loc[["Isolation Forest", "LOF", "Z modificado (MAD)"]]
    x = np.arange(3); w = 0.26
    fig, ax = plt.subplots(figsize=(COL_W, 2.6))
    series = [("precision", t["prec"], "#ffffff", ""), ("recall", t["rec"], "#8c8c8c", "////"), ("f1", t["f1"], "#1a1a1a", "")]
    for i, (col, lab, colr, h) in enumerate(series):
        bars = ax.bar(x + (i - 1) * w, s[col], w * 0.9, label=lab, color=colr, hatch=h, edgecolor="#000000", linewidth=0.5)
        for b_, v in zip(bars, s[col]):
            ax.text(b_.get_x() + b_.get_width() / 2, v + 0.02, num(v, 3, lang), ha="center", va="bottom", fontsize=7,
                    rotation=90)
    ax.axhline(0.030, ls="--", lw=0.8, color=INK, label=t["rand"])
    ax.set_xticks(x, t["methods"]); ax.set_ylim(0, 1.05); ax.set_ylabel(t["val"])
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: num(v, 1, lang)))
    ax.legend(ncol=2, frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.0), handlelength=1.6, columnspacing=1.2)
    style(ax)
    save(fig, out, "fig_metricas_sinteticas" if lang == "es" else "fig_synthetic_metrics")


def fig_kpi(lang, out):
    t = TXT[lang]
    k = off.KPI_SENSITIVITY
    y = np.arange(len(k)); h = 0.27
    fig, ax = plt.subplots(figsize=(COL_W, 3.5))
    for i, (col, key, lab) in enumerate([("Isolation Forest", "IF", "Isolation Forest"), ("LOF", "LOF", "LOF"),
                                         ("Z modificado", "Z", t["methods"][2].replace("\n", " "))]):
        bars = ax.barh(y + (i - 1) * h, k[col], h * 0.9, label=lab, **bar_kw(key))
        for b_, v in zip(bars, k[col]):
            ax.text(v + 0.8, b_.get_y() + b_.get_height() / 2, num(v, 1, lang), va="center", fontsize=6.8)
    ax.set_yticks(y, t["kpis"]); ax.invert_yaxis(); ax.set_xlim(0, 75)
    ax.set_xlabel(t["chg"])
    ax.xaxis.grid(True, color=GRID, lw=0.5); ax.set_axisbelow(True)
    for s_ in ("top", "right"):
        ax.spines[s_].set_visible(False)
    ax.legend(ncol=3, frameon=False, loc="lower center", bbox_to_anchor=(0.32, 1.0), handlelength=1.4, columnspacing=0.9)
    save(fig, out, "fig_sensibilidad_kpi" if lang == "es" else "fig_kpi_sensitivity")


def fig_flags(lang, out):
    t = TXT[lang]
    fig, (a, b) = plt.subplots(1, 2, figsize=(TEXT_W, 2.5), gridspec_kw={"width_ratios": [1, 1.3], "wspace": 0.25})
    vals = [off.FULL_DATASET["if_flagged"], off.FULL_DATASET["lof_flagged"], off.FULL_DATASET["mad_flagged"]]
    pct = [v / off.QUALITY["invoices"] * 100 for v in vals]
    for i, key in enumerate(["IF", "LOF", "Z"]):
        a.bar(i, vals[i], 0.6, **bar_kw(key))
        a.text(i, vals[i] + 400, f"{num(vals[i], 0, lang)}\n({num(pct[i], 1, lang)} %)", ha="center", va="bottom", fontsize=8)
    a.set_xticks(range(3), t["methods"]); a.set_ylim(0, 27000); a.set_ylabel(t["flag_y"])
    a.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: num(v, 0, lang)))
    style(a); panel(a, "(a)")
    comp = off.COMPOSITION
    x = np.arange(3); w = 0.36
    b1 = b.bar(x - w / 2, comp["base_pct"], w * 0.92, color="#ffffff", edgecolor="#000000", lw=0.5, label=t["base"])
    b2 = b.bar(x + w / 2, comp["enriquecido_pct"], w * 0.92, color="#1a1a1a", edgecolor="#000000", lw=0.5, label=t["enr"])
    for bars_ in (b1, b2):
        for b_ in bars_:
            v = b_.get_height()
            b.text(b_.get_x() + b_.get_width() / 2, v + 1.5, num(v, 1, lang), ha="center", fontsize=8)
    b.set_xticks(x, [f"{tt.replace(chr(10), ' ')}\n(n = {num(n, 0, lang)})" for tt, n in zip(t["types"], comp["facturas"])])
    b.set_ylim(0, 105); b.set_ylabel(t["rate"])
    b.legend(frameon=False, loc="upper left")
    style(b); panel(b, "(b)")
    save(fig, out, "fig_facturas_marcadas" if lang == "es" else "fig_flagged_invoices")


def fig_quality(lang, out):
    t = TXT[lang]
    q = off.QUALITY
    fig, (a, b) = plt.subplots(1, 2, figsize=(COL_W, 2.45), gridspec_kw={"width_ratios": [1.45, 1], "wspace": 0.38})
    vals = [q["completeness"], q["uniqueness"], q["validity"]]
    bars = a.bar(range(3), [v * 100 for v in vals], 0.6, color="#8c8c8c", edgecolor="#000000", lw=0.5)
    for b_, v in zip(bars, vals):
        a.text(b_.get_x() + b_.get_width() / 2, v * 100 + 0.1, num(v, 3, lang), ha="center", fontsize=7.5)
    a.set_ylim(96, 100.6); a.set_xticks(range(3), t["dims"], fontsize=6.8); a.set_ylabel("%")
    a.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: num(v, 0, lang)))
    style(a); panel(a, "(a)")
    contrib = [40 * q["completeness"], 30 * q["uniqueness"], 30 * q["validity"]]
    bottom = 0
    fills = [("#1a1a1a", "#ffffff"), ("#7a7a7a", "#ffffff"), ("#d0d0d0", "#000000")]
    names = [d.split("\n")[0] for d in t["dims"]]
    for c_, (colr, txtc), nm in zip(contrib, fills, names):
        b.bar(0, c_, 0.6, bottom=bottom, color=colr, edgecolor="#000000", lw=0.5)
        b.text(0, bottom + c_ / 2, num(c_, 1, lang), ha="center", va="center", fontsize=7.5, color=txtc)
        b.text(0.36, bottom + c_ / 2, nm, ha="left", va="center", fontsize=7)
        bottom += c_
    b.bar(0, 100 - bottom, 0.6, bottom=bottom, color="#ffffff", edgecolor="#000000", lw=0.5, hatch="////")
    b.text(0.36, 99.4, f"{t['lost']}: {num(100 - bottom, 1, lang)}", ha="left", va="center", fontsize=7)
    b.text(0, 102, num(q["quality_index"], 1, lang), ha="center", va="bottom", fontsize=8, fontweight="bold")
    b.set_xlim(-0.4, 1.45); b.set_ylim(0, 112); b.set_xticks([]); b.set_ylabel(t["pts"])
    style(b); panel(b, "(b)")
    save(fig, out, "fig_calidad" if lang == "es" else "fig_quality")


OFFICIAL = ROOT / "results" / "official"


def fig_overlap(lang, out):
    """Jaccard entre los rankings de los detectores (ejecución completa del pipeline)."""
    import pandas as pd
    o = pd.read_csv(OFFICIAL / "pipeline_traslape_top_k.csv")
    pairs = [("Isolation Forest", "LOF"), ("Isolation Forest", "MAD"), ("LOF", "MAD")]
    styles = [("#1a1a1a", ""), ("#ffffff", ""), ("#8c8c8c", "////")]
    fr = sorted(o.top_fraction_pct.unique())
    x = np.arange(len(fr)); w = 0.26
    fig, ax = plt.subplots(figsize=(COL_W, 2.5))
    for i, ((a, b), (colr, h)) in enumerate(zip(pairs, styles)):
        v = [o[(o.detector_a == a) & (o.detector_b == b) & (o.top_fraction_pct == f)].jaccard_pct.item() for f in fr]
        bars = ax.bar(x + (i - 1) * w, v, w * 0.9, color=colr, hatch=h, edgecolor="#000000", lw=0.5,
                      label=f"IF - {b}" if a == "Isolation Forest" else f"{a} - {b}")
        for b_, val in zip(bars, v):
            ax.text(b_.get_x() + b_.get_width() / 2, val + 1, num(val, 1, lang), ha="center", va="bottom",
                    fontsize=6.6, rotation=90)
    ax.set_xticks(x, [f"Top {num(f, 0, lang)} %" for f in fr]); ax.set_ylim(0, 68)
    ax.set_ylabel("Jaccard (%)")
    ax.legend(ncol=3, frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.0), handlelength=1.4, columnspacing=1)
    style(ax)
    save(fig, out, "fig_traslape" if lang == "es" else "fig_overlap")


def fig_revenue(lang, out):
    """Cambio con signo del ingreso registrado al excluir las facturas de cada escenario."""
    import pandas as pd
    k = pd.read_csv(OFFICIAL / "pipeline_sensibilidad_kpi.csv")
    k = k[k.kpi == "recorded_revenue"].set_index("scenario")
    order = ["Isolation Forest", "LOF", "MAD", "Current_composite_ranking_top_3pct_exploratory"]
    names = {"es": ["Isolation\nForest", "LOF", "Z modificado\n(MAD)", "Ranking\ncompuesto 3 %"],
             "en": ["Isolation\nForest", "LOF", "Modified\nz-score (MAD)", "Composite\nranking 3%"]}[lang]
    v = [k.loc[s, "difference_pct_of_observed"] for s in order]
    fig, ax = plt.subplots(figsize=(COL_W, 2.4))
    fills = [("#1a1a1a", ""), ("#8c8c8c", "////"), ("#c4c4c4", "...."), ("#ffffff", "")]
    for i, (val, (colr, h)) in enumerate(zip(v, fills)):
        ax.bar(i, val, 0.6, color=colr, hatch=h, edgecolor="#000000", lw=0.5)
        ax.text(i, val + (1.5 if val >= 0 else -1.5), num(val, 1, lang), ha="center",
                va="bottom" if val >= 0 else "top", fontsize=7.5)
    ax.axhline(0, color="#000000", lw=0.6)
    ax.set_xticks(range(4), names); ax.set_ylim(-8, 70)
    ax.set_ylabel("Cambio del ingreso registrado (%)" if lang == "es" else "Change in recorded revenue (%)")
    style(ax)
    save(fig, out, "fig_sensibilidad_ingreso" if lang == "es" else "fig_revenue_sensitivity")


def main():
    for lang in ("es", "en"):
        out = Path(__file__).resolve().parent / lang
        out.mkdir(parents=True, exist_ok=True)
        fig_metrics(lang, out); fig_kpi(lang, out); fig_flags(lang, out); fig_quality(lang, out)
        fig_overlap(lang, out); fig_revenue(lang, out)
        print("figuras listas en", out)


if __name__ == "__main__":
    main()
