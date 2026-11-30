"""Estilo visual común del tablero y de las figuras del artículo."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio

# Paleta categórica validada (orden fijo, nunca se recicla).
METHOD_COLORS = {
    "Isolation Forest": "#257de0",
    "LOF": "#f47230",
    "Z modificado": "#00b894",
    "Z modificado (MAD)": "#00b894",
    "Azar (valor esperado)": "#9a9a9a",
}
NEUTRAL = "#9a9a9a"
NEUTRAL_LIGHT = "#d9dde3"
ACCENT = "#1b64be"
TEXT = "#1f2933"
TEXT_2 = "#5b6573"
GRID = "#e6e9ee"
SURFACE = "#ffffff"
SEQ = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]

METHOD_KEYS = {"Isolation Forest": "if_flag", "LOF": "lof_flag", "Z modificado": "mad_flag"}


def register_template() -> None:
    t = go.layout.Template()
    t.layout = go.Layout(
        font=dict(family="Inter, Segoe UI, Arial, sans-serif", size=13, color=TEXT),
        paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
        colorway=["#257de0", "#f47230", "#00b894", "#f2a600"],
        margin=dict(l=10, r=10, t=48, b=10),
        title=dict(font=dict(size=15, color=TEXT), x=0, xanchor="left"),
        xaxis=dict(showgrid=False, linecolor="#c3c9d1", ticks="outside", tickcolor="#c3c9d1",
                   title=dict(font=dict(color=TEXT_2))),
        yaxis=dict(gridcolor=GRID, zeroline=False, linecolor="rgba(0,0,0,0)",
                   title=dict(font=dict(color=TEXT_2))),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1,
                    font=dict(color=TEXT_2)),
        hoverlabel=dict(bgcolor="white", bordercolor="#c3c9d1", font=dict(color=TEXT)),
        bargap=0.25,
        separators=",.",
    )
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
:root { --ink:#1f2933; --ink2:#5b6573; --line:#e3e7ec; --accent:#1b64be; --soft:#f5f7fa; }
.block-container { padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1400px; }
h1, h2, h3 { color: var(--ink); letter-spacing: -0.01em; }
h1 { font-size: 1.75rem !important; font-weight: 700 !important; }
.page-sub { color: var(--ink2); font-size: 0.98rem; margin-top: -0.6rem; margin-bottom: 1.2rem; }
.kpi { background: #fff; border: 1px solid var(--line); border-radius: 10px; padding: 14px 16px;
       height: 100%; box-shadow: 0 1px 2px rgba(16,24,40,.04); }
.kpi .lbl { color: var(--ink2); font-size: .78rem; text-transform: uppercase; letter-spacing: .04em; }
.kpi .val { color: var(--ink); font-size: 1.55rem; font-weight: 700; margin-top: 2px; line-height: 1.2; }
.kpi .sub { color: var(--ink2); font-size: .80rem; margin-top: 2px; }
.kpi.accent { border-left: 4px solid var(--accent); }
.note { background: var(--soft); border: 1px solid var(--line); border-radius: 10px; padding: 14px 18px;
        color: var(--ink); font-size: .93rem; line-height: 1.55; }
.note b { color: var(--ink); }
.callout { border-radius: 10px; padding: 16px 20px; background: #eef5fd; border: 1px solid #cce3fd; }
.callout .big { font-size: 1.35rem; font-weight: 700; color: #0e3d7e; }
.callout.orange { background: #fff3ec; border-color: #fbd3bd; }
.callout.orange .big { color: #9a3a0b; }
.tag { display:inline-block; padding: 2px 9px; border-radius: 999px; font-size: .76rem; font-weight: 600;
       border: 1px solid var(--line); margin-right: 6px; background:#fff; color: var(--ink); }
.badge-off { display:inline-block; padding: 3px 10px; border-radius: 6px; font-size: .75rem; font-weight: 700;
       background: #0e3d7e; color: #fff; letter-spacing: .03em; }
.badge-run { display:inline-block; padding: 3px 10px; border-radius: 6px; font-size: .75rem; font-weight: 700;
       background: #fff3ec; color: #9a3a0b; border: 1px solid #fbd3bd; letter-spacing: .03em; }
[data-testid="stSidebar"] { background: #f7f9fb; border-right: 1px solid var(--line); }
[data-testid="stMetricValue"] { font-size: 1.4rem; }
</style>
"""


def kpi_html(label: str, value: str, sub: str = "", accent: bool = False, help_: str = "") -> str:
    title = f' title="{help_}"' if help_ else ""
    return (f'<div class="kpi{" accent" if accent else ""}"{title}><div class="lbl">{label}</div>'
            f'<div class="val">{value}</div><div class="sub">{sub}</div></div>')
