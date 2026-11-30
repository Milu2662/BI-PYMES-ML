import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.common import page_header, kpi_row, note, get_bundle, plot, ds
from src.visualization import fmt_int, fmt_num, fmt_pct, fmt_money, ACCENT, SEQ, NEUTRAL

page_header("Resumen ejecutivo", "Lo principal del conjunto de datos y de su calidad en una sola vista.")
b = get_bundle()
L, I, q = b.lines, b.invoices, b.quality

n_lines = len(L)
n_inv = I["InvoiceNo"].nunique()
n_cust = int(L["CustomerID"].nunique())
n_canc = int(I["is_cancellation_invoice"].sum())
miss_rows = int(L[["Description", "CustomerID"]].isna().any(axis=1).sum())

kpi_row([
    ("Transacciones", fmt_int(n_lines), "líneas de factura", True),
    ("Facturas", fmt_int(n_inv), f"{fmt_num(n_lines / n_inv, 1)} líneas por factura"),
    ("Clientes identificados", fmt_int(n_cust), "con Customer ID"),
    ("Facturas de cancelación", fmt_int(n_canc), fmt_pct(n_canc / n_inv * 100) + " de las facturas"),
    ("Índice de calidad", fmt_num(q["observed_quality_index"], 1) + " / 100", "40 % completitud, 30 % unicidad, 30 % validez", True),
    ("Líneas con faltantes", fmt_pct(miss_rows / n_lines * 100), f"{fmt_int(miss_rows)} líneas sin cliente o descripción"),
])
st.write("")

m = ds.monthly_summary(L)
c1, c2 = st.columns(2)
with c1:
    fig = go.Figure(go.Bar(x=m["month"], y=m["invoices"], marker_color=ACCENT, marker_cornerradius=3,
                           hovertemplate="%{x|%b %Y}<br>%{y:,} facturas<extra></extra>"))
    fig.update_layout(title="Facturas por mes", yaxis_title="Facturas", height=340)
    plot(fig, "r_inv")
with c2:
    fig = go.Figure(go.Scatter(x=m["month"], y=m["revenue"], mode="lines+markers", line=dict(color=ACCENT, width=2),
                               marker=dict(size=7), hovertemplate="%{x|%b %Y}<br>£ %{y:,.0f}<extra></extra>"))
    fig.update_layout(title="Ingreso registrado por mes (libras esterlinas)", yaxis_title="£", height=340,
                      hovermode="x unified")
    plot(fig, "r_rev")

c3, c4, c5 = st.columns([1.25, 1, 1])
with c3:
    qv = I["total_quantity"]
    lo, hi = qv.quantile(0.01), qv.quantile(0.99)
    fig = go.Figure(go.Histogram(x=qv.clip(lo, hi), nbinsx=60, marker_color=SEQ[3],
                                 hovertemplate="Cantidad %{x}<br>%{y:,} facturas<extra></extra>"))
    fig.update_layout(title="Cantidad total por factura (percentiles 1 a 99)", xaxis_title="Unidades",
                      yaxis_title="Facturas", height=330, bargap=0.05)
    plot(fig, "r_qty")
with c4:
    comp = I["invoice_type_es"].value_counts().reindex(["Solo productos", "Mixta", "Solo códigos especiales"], fill_value=0)
    fig = go.Figure(go.Bar(y=comp.index, x=comp.values, orientation="h", marker_color=[ACCENT, SEQ[2], NEUTRAL],
                           marker_cornerradius=3, text=[fmt_int(v) for v in comp.values], textposition="outside",
                           hovertemplate="%{y}: %{x:,} facturas<extra></extra>", cliponaxis=False))
    fig.update_layout(title="Composición de las facturas", xaxis_title="Facturas", height=330,
                      yaxis=dict(autorange="reversed"), margin=dict(r=60))
    plot(fig, "r_comp")
with c5:
    dims = pd.DataFrame({"dim": ["Completitud", "Unicidad", "Validez"],
                         "v": [q["completeness"], q["uniqueness"], q["rule_based_validity"]]})
    fig = go.Figure(go.Bar(x=dims["dim"], y=dims["v"] * 100, marker_color=ACCENT, marker_cornerradius=3,
                           text=[fmt_num(v * 100, 1) + " %" for v in dims["v"]], textposition="outside",
                           hovertemplate="%{x}: %{y:.2f} %<extra></extra>", cliponaxis=False))
    fig.update_layout(title="Dimensiones de calidad", yaxis=dict(range=[90, 101], title="%"), height=330)
    plot(fig, "r_dims")

note(
    "<b>Cómo leer esta página.</b> El índice de calidad es alto porque casi todas las celdas están llenas y "
    "casi no hay valores imposibles. El campo más incompleto es el identificador de cliente, que falta en el "
    f"{fmt_pct(L['CustomerID'].isna().mean() * 100)} de las líneas. Un índice alto no quiere decir que no haya "
    "facturas extremas: hay ajustes manuales de más de 10.000 libras y pedidos muy grandes que pesan mucho en "
    "los indicadores. Esas facturas son las que revisan las páginas de detección y sensibilidad. "
    f"El ingreso registrado total del periodo es {fmt_money(L['Revenue'].sum())}; es ingreso facturado, no utilidad."
)
