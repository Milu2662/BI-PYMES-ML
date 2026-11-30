import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.common import page_header, kpi_html, get_bundle, plot, DISCLAIMER
from src.anomaly_service import FEATURE_LABELS
from src.visualization import fmt_int, fmt_num, fmt_pct, fmt_money, METHOD_COLORS, ACCENT, NEUTRAL_LIGHT

page_header("Explorador de facturas", "Ficha de cada factura, con los métodos que la marcaron y su posición frente al resto.")
b = get_bundle()
I, L = b.invoices, b.lines

f1, f2, f3, f4 = st.columns([1.4, 1.4, 1.2, 1.2])
with f1:
    types = st.multiselect("Tipo de factura", ["Solo productos", "Mixta", "Solo códigos especiales"], placeholder="Todos")
with f2:
    marked = st.selectbox("Estado", ["Todas", "Marcadas por algún método", "Marcadas por los tres", "No marcadas"])
with f3:
    canc = st.selectbox("Cancelación", ["Todas", "Solo cancelaciones", "Sin cancelaciones"])
with f4:
    methods = st.multiselect("Marcada por", ["Isolation Forest", "LOF", "Z modificado"], placeholder="Todos")

v = I
if types:
    v = v[v["invoice_type_es"].isin(types)]
if marked == "Marcadas por algún método":
    v = v[v["n_methods"] > 0]
elif marked == "Marcadas por los tres":
    v = v[v["n_methods"] == 3]
elif marked == "No marcadas":
    v = v[v["n_methods"] == 0]
if canc == "Solo cancelaciones":
    v = v[v["is_cancellation_invoice"]]
elif canc == "Sin cancelaciones":
    v = v[~v["is_cancellation_invoice"]]
key = {"Isolation Forest": "if_flag", "LOF": "lof_flag", "Z modificado": "mad_flag"}
for m in methods:
    v = v[v[key[m]] == 1]

st.caption(f"{fmt_int(len(v))} facturas cumplen los filtros.")
q = st.text_input("Número de factura", placeholder="Escribe un número, por ejemplo 537632, A563185 o C489449")
options = v["InvoiceNo"].astype(str)
if q:
    options = options[options.str.contains(q.strip(), case=False)]
options = options.head(500).tolist()
if not q and "537632" in set(v["InvoiceNo"].astype(str)) and "537632" not in options:
    options = ["537632"] + options
if not options:
    st.info("No hay facturas con ese número y esos filtros.")
    st.stop()
default = "537632" if "537632" in options else options[0]
inv_id = st.selectbox("Factura", options, index=options.index(default))
row = I[I["InvoiceNo"].astype(str) == inv_id].iloc[0]

st.divider()
h1, h2 = st.columns([1.3, 2])
with h1:
    st.markdown(f"### Factura {inv_id}")
    st.markdown(f"<span class='tag'>{row['invoice_type_es']}</span>"
                f"<span class='tag'>{'Cancelación' if row['is_cancellation_invoice'] else 'Venta'}</span>"
                f"<span class='tag'>{row['country']}</span>", unsafe_allow_html=True)
    date = pd.to_datetime(row["invoice_date"])
    st.caption(f"Fecha: {date:%d/%m/%Y %H:%M}. Cliente: {'sin identificar' if pd.isna(row['customer_id']) else int(row['customer_id'])}.")
    st.markdown("**Métodos que la marcaron**")
    tags = []
    for m, k in key.items():
        if row[k] == 1:
            tags.append(f"<span class='tag' style='border-color:{METHOD_COLORS[m]};color:{METHOD_COLORS[m]}'>● {m}</span>")
    st.markdown(" ".join(tags) if tags else "Ningún método la marcó.", unsafe_allow_html=True)
    if tags:
        st.caption(DISCLAIMER)
with h2:
    cc = st.columns(4)
    cc[0].markdown(kpi_html("Líneas", fmt_int(row["line_count"])), unsafe_allow_html=True)
    cc[1].markdown(kpi_html("Cantidad total", fmt_int(row["total_quantity"])), unsafe_allow_html=True)
    cc[2].markdown(kpi_html("Ingreso total", fmt_money(row["total_revenue"])), unsafe_allow_html=True)
    cc[3].markdown(kpi_html("Precio unitario medio", "£ " + fmt_num(row["mean_unit_price"], 2)), unsafe_allow_html=True)

st.write("")
vars_ = ["line_count", "total_quantity", "mean_quantity", "mean_unit_price", "total_revenue", "revenue_abs",
         "min_unit_price", "max_unit_price", "cancellation_line_share", "special_line_share"]
pct = [float((I[c] < row[c]).mean() * 100 + (I[c] == row[c]).mean() * 50) for c in vars_]
c1, c2 = st.columns([1.2, 1])
with c1:
    fig = go.Figure(go.Bar(y=[FEATURE_LABELS[c] for c in vars_], x=pct, orientation="h", marker_cornerradius=3,
                           marker_color=[ACCENT if (p > 97.5 or p < 2.5) else "#c8c8c8" for p in pct],
                           text=[fmt_num(p, 1) for p in pct], textposition="outside", cliponaxis=False,
                           customdata=[row[c] for c in vars_],
                           hovertemplate="%{y}<br>Valor: %{customdata:,.2f}<br>Percentil: %{x:.1f}<extra></extra>"))
    fig.add_vline(x=50, line_dash="dot", line_color="#444444")
    fig.update_layout(title="Percentil de la factura en cada variable (50 = mediana)", height=400,
                      xaxis=dict(range=[0, 108], title="Percentil dentro de las 53.628 facturas"),
                      yaxis=dict(autorange="reversed"))
    plot(fig, "f_pct")
    st.caption("Las barras oscuras están por debajo del percentil 2,5 o por encima del 97,5.")
with c2:
    var = st.selectbox("Comparar con la distribución de", ["revenue_abs", "total_quantity", "line_count", "mean_unit_price"],
                       format_func=lambda c: FEATURE_LABELS[c])
    x = I[var]
    pos = x[x > 0]
    fig = go.Figure(go.Histogram(x=np.log10(pos), nbinsx=70, marker_color=NEUTRAL_LIGHT, name="Todas las facturas",
                                 hovertemplate="%{y:,} facturas<extra></extra>"))
    if row[var] > 0:
        fig.add_vline(x=np.log10(row[var]), line_color="#b5532a", line_width=3,
                      annotation_text=f"Factura {inv_id}", annotation_position="top")
    fig.update_layout(title=f"{FEATURE_LABELS[var]} (escala log10)", height=360, xaxis_title="log10 del valor",
                      yaxis_title="Facturas", bargap=0.03)
    plot(fig, "f_hist")

st.markdown("**Líneas de la factura**")
lines = L[L["InvoiceNo"].astype(str) == inv_id][["StockCode", "Description", "Quantity", "UnitPrice", "Revenue",
                                                 "InvoiceDate", "SourceSheet"]].astype({"StockCode": str})
st.dataframe(lines.rename(columns={"StockCode": "Código", "Description": "Descripción", "Quantity": "Cantidad",
                                   "UnitPrice": "Precio", "Revenue": "Ingreso", "InvoiceDate": "Fecha", "SourceSheet": "Hoja"}),
             hide_index=True, width="stretch", height=min(400, 38 + 35 * len(lines)))
