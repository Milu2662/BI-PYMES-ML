"""Estilo visual común del tablero y de las figuras del artículo."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio

# Paleta categórica validada (orden fijo, nunca se recicla).
METHOD_COLORS = {
    "Isolation Forest": "#1a1a1a",
    "LOF": "#2f5d8c",
    "Z modificado": "#b5532a",
    "Z modificado (MAD)": "#b5532a",
    "Azar (valor esperado)": "#a0a0a0",
}
NEUTRAL = "#a0a0a0"
NEUTRAL_LIGHT = "#e0e0e0"
ACCENT = "#222222"
TEXT = "#111111"
TEXT_2 = "#444444"
GRID = "#ebebeb"
SURFACE = "#ffffff"
BLUE, RED = "#2f5d8c", "#b5532a"  # únicos colores además del negro y los grises
SEQ = ["#d9d9d9", "#c8c8c8", "#a6a6a6", "#7a7a7a", "#555555", "#333333", "#1a1a1a"]

METHOD_KEYS = {"Isolation Forest": "if_flag", "LOF": "lof_flag", "Z modificado": "mad_flag"}


def register_template() -> None:
    t = go.layout.Template()
    t.layout = go.Layout(
        font=dict(family="Source Sans Pro, Arial, sans-serif", size=13, color=TEXT),
        paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
        colorway=["#1a1a1a", "#2f5d8c", "#b5532a", "#9e9e9e"],
        margin=dict(l=10, r=10, t=48, b=10),
        title=dict(font=dict(size=14, color=TEXT), x=0, xanchor="left"),
        xaxis=dict(showgrid=False, linecolor="#9e9e9e", ticks="outside", tickcolor="#9e9e9e",
                   title=dict(font=dict(color=TEXT_2))),
        yaxis=dict(gridcolor=GRID, zeroline=False, linecolor="rgba(0,0,0,0)",
                   title=dict(font=dict(color=TEXT_2))),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1,
                    font=dict(color=TEXT_2)),
        hoverlabel=dict(bgcolor="white", bordercolor="#9e9e9e", font=dict(color=TEXT)),
        bargap=0.25,
        separators=",.",
    )
    t.data.bar = [go.Bar(marker=dict(line=dict(color="#333333", width=0.6)))]
    t.data.histogram = [go.Histogram(marker=dict(line=dict(color="#333333", width=0.4)))]
    pio.templates["bipymes"] = t
    pio.templates.default = "bipymes"


def _bad(x) -> bool:
    try:
        return x is None or (isinstance(x, float) and x != x) or pd.isna(x)
    except (TypeError, ValueError):
        return False


def fmt_int(x) -> str:
    """Formato con punto de miles, como en el artículo."""
    if _bad(x):
        return "-"
    return f"{int(round(x)):,}".replace(",", ".")


def fmt_num(x, d=1) -> str:
    if _bad(x):
        return "-"
    s = f"{x:,.{d}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_pct(x, d=1) -> str:
    if _bad(x):
        return "-"
    return fmt_num(x, d) + " %"


def fmt_money(x) -> str:
    if _bad(x):
        return "-"
    return "£ " + fmt_num(x, 0)


CSS = """
<style>
:root { --ink:#111111; --ink2:#444444; --line:#d6d6d6; --accent:#222222; --soft:#f6f6f6; }
.block-container { padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1400px; }
h1, h2, h3 { color: var(--ink); letter-spacing: -0.01em; }
h1 { font-size: 1.75rem !important; font-weight: 700 !important; }
.page-sub { color: var(--ink2); font-size: 0.98rem; margin-top: -0.6rem; margin-bottom: 1.2rem; }
.kpi { background: #fff; border: 1px solid var(--line); border-radius: 4px; padding: 12px 14px;
       height: 100%; }
.kpi .lbl { color: var(--ink2); font-size: .85rem; }
.kpi .val { color: var(--ink); font-size: 1.55rem; font-weight: 700; margin-top: 2px; line-height: 1.2; }
.kpi .sub { color: var(--ink2); font-size: .80rem; margin-top: 2px; }
.kpi.accent { }
.note { background: #ffffff; border: 1px solid var(--line); border-radius: 4px; padding: 14px 18px;
        color: var(--ink); font-size: .93rem; line-height: 1.55; }
.note b { color: var(--ink); }
.callout { border-radius: 4px; padding: 14px 18px; background: #ffffff; border: 1px solid #bfbfbf; color: var(--ink); }
.callout .big { font-size: 1.15rem; font-weight: 700; color: var(--ink); }
.callout.orange { background: #ffffff; border-color: #bfbfbf; }
.callout.orange .big { color: #000000; }
.tag { display:inline-block; padding: 2px 9px; border-radius: 4px; font-size: .78rem; font-weight: 400;
       border: 1px solid var(--line); margin-right: 6px; background:#fff; color: var(--ink); }
.badge-off { display:inline-block; padding: 2px 9px; border-radius: 4px; font-size: .78rem; font-weight: 600;
       background: #ffffff; color: var(--ink); border: 1px solid #111111; }
.badge-run { display:inline-block; padding: 2px 9px; border-radius: 4px; font-size: .78rem; font-weight: 600;
       background: #ffffff; color: #000000; border: 1px solid #bfbfbf; letter-spacing: .03em; }
table.resumen { border-collapse: collapse; width: 100%; font-size: .95rem; margin: .2rem 0 1rem 0; }
table.resumen td { border-top: 1px solid var(--line); border-bottom: 1px solid var(--line); padding: 5px 10px 5px 0;
                   color: var(--ink); vertical-align: top; }
table.resumen td.v { text-align: right; font-weight: 600; white-space: nowrap; padding-right: 18px; }
table.resumen td.s { color: var(--ink2); }
p.dato { font-size: .95rem; color: var(--ink); margin: 0 0 .3rem 0; }
.lead { font-size: .95rem; color: var(--ink); line-height: 1.55; margin-bottom: .6rem; }
[data-testid="stSidebar"] { background: #f6f6f6; border-right: 1px solid var(--line); }
[data-testid="stMetricValue"] { font-size: 1.4rem; }
</style>
"""


def kpi_html(label: str, value: str, sub: str = "", accent: bool = False, help_: str = "") -> str:
    """Dato suelto en una línea de texto: etiqueta y valor con el mismo tamaño de letra."""
    extra = f" ({sub})" if sub else ""
    return f'<p class="dato">{label}: <b>{value}</b>{extra}</p>'


def kpi_table(items: list[tuple]) -> str:
    """Tabla simple con una fila por indicador, sin recuadros."""
    rows = []
    for it in items:
        label, value = it[0], it[1]
        sub = it[2] if len(it) > 2 else ""
        rows.append(f"<tr><td>{label}</td><td class='v'>{value}</td><td class='s'>{sub}</td></tr>")
    return "<table class='resumen'>" + "".join(rows) + "</table>"
