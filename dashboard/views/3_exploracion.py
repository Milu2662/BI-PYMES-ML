import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.common import page_header, kpi_row, note, get_bundle, plot, ds
from src.visualization import fmt_int, fmt_num, fmt_pct, fmt_money, ACCENT, SEQ, NEUTRAL

page_header("Análisis exploratorio", "Comportamiento comercial del conjunto: ventas, facturas, precios, clientes y cancelaciones.")
b = get_bundle()
L, I = b.lines, b.invoices

# Filtros en una fila
dmin, dmax = L["InvoiceDate"].min().date(), L["InvoiceDate"].max().date()
f1, f2, f3 = st.columns([2, 2, 1.2])
with f1:
    rng = st.date_input("Periodo", value=(dmin, dmax), min_value=dmin, max_value=dmax, format="DD/MM/YYYY")
with f2:
    countries = L["Country"].value_counts()
    sel_c = st.multiselect("Países", countries.index.tolist(), placeholder="Todos los países")
with f3:
    var = st.selectbox("Serie mensual", ["Ingreso registrado", "Cantidad", "Facturas", "Clientes", "Líneas"])

if isinstance(rng, tuple) and len(rng) == 2:
    d0, d1 = pd.Timestamp(rng[0]), pd.Timestamp(rng[1]) + pd.Timedelta(days=1)
else:
    d0, d1 = pd.Timestamp(dmin), pd.Timestamp(dmax) + pd.Timedelta(days=1)
mask = (L["InvoiceDate"] >= d0) & (L["InvoiceDate"] < d1)
if sel_c:
    mask &= L["Country"].isin(sel_c)
Lf = L.loc[mask]
if Lf.empty:
    st.info("No hay transacciones con esos filtros.")
    st.stop()
inv_ids = set(Lf["InvoiceNo"].astype(str).unique())
If = I[I["InvoiceNo"].astype(str).isin(inv_ids)]

kpi_row([
    ("Ingreso registrado", fmt_money(Lf["Revenue"].sum()), "suma de cantidad × precio", True),
    ("Facturas", fmt_int(Lf["InvoiceNo"].nunique())),
    ("Clientes", fmt_int(Lf["CustomerID"].nunique())),
    ("Ticket mediano", fmt_money(If.loc[~If.is_cancellation_invoice, "total_revenue"].median()), "por factura de venta"),
    ("Tasa de cancelación", fmt_pct(If["is_cancellation_invoice"].mean() * 100), "de las facturas"),
])
st.write("")

m = ds.monthly_summary(Lf)
col = {"Ingreso registrado": "revenue", "Cantidad": "quantity", "Facturas": "invoices",
       "Clientes": "customers", "Líneas": "lines"}[var]
fig = go.Figure(go.Scatter(x=m["month"], y=m[col], mode="lines+markers", line=dict(color=ACCENT, width=2),
                           marker=dict(size=7), fill="tozeroy", fillcolor="rgba(37,125,224,0.08)",
                           hovertemplate="%{x|%b %Y}<br>%{y:,.0f}<extra></extra>"))
fig.update_layout(title=f"{var} por mes", height=330, hovermode="x unified")
plot(fig, "e_month")

c1, c2 = st.columns(2)
with c1:
    rev = If.loc[If["total_revenue"] > 0, "total_revenue"]
    fig = go.Figure(go.Histogram(x=np.log10(rev), nbinsx=70, marker_color=SEQ[3],
                                 hovertemplate="10^%{x:.1f} libras<br>%{y:,} facturas<extra></extra>"))
    ticks = [1, 10, 100, 1_000, 10_000, 100_000]
    fig.update_layout(title="Ingreso por factura (escala logarítmica)", height=320, bargap=0.03,
                      xaxis=dict(tickvals=np.log10(ticks), ticktext=[fmt_int(t) for t in ticks], title="£ por factura"),
                      yaxis_title="Facturas")
    plot(fig, "e_revhist")
    st.caption(f"Se muestran las {fmt_int(len(rev))} facturas con ingreso positivo. La cola derecha son pedidos mayoristas y ajustes.")
with c2:
    p = Lf.loc[(Lf["UnitPrice"] > 0), "UnitPrice"]
    fig = go.Figure(go.Histogram(x=np.log10(p), nbinsx=70, marker_color=SEQ[4],
                                 hovertemplate="10^%{x:.1f} libras<br>%{y:,} líneas<extra></extra>"))
    ticks = [0.01, 0.1, 1, 10, 100, 1_000, 10_000]
    fig.update_layout(title="Precio unitario por línea (escala logarítmica)", height=320, bargap=0.03,
                      xaxis=dict(tickvals=np.log10(ticks), ticktext=["0,01", "0,1", "1", "10", "100", "1.000", "10.000"],
                                 title="£ por unidad"), yaxis_title="Líneas")
    plot(fig, "e_price")
    st.caption(f"Precio mediano: £ {fmt_num(p.median(), 2)}. Los precios de miles de libras son códigos especiales (M, AMAZONFEE, B).")

c3, c4 = st.columns(2)
with c3:
    cust = Lf.dropna(subset=["CustomerID"]).groupby("CustomerID").agg(fact=("InvoiceNo", "nunique"), ing=("Revenue", "sum"))
    bins = [0, 1, 2, 5, 10, 25, 50, 10_000]
    labels = ["1", "2", "3-5", "6-10", "11-25", "26-50", "más de 50"]
    cut = pd.cut(cust["fact"], bins=bins, labels=labels).value_counts().reindex(labels)
    fig = go.Figure(go.Bar(x=labels, y=cut.values, marker_color=ACCENT, marker_cornerradius=3,
                           hovertemplate="%{x} facturas: %{y:,} clientes<extra></extra>"))
    fig.update_layout(title="Clientes según número de facturas", xaxis_title="Facturas por cliente",
                      yaxis_title="Clientes", height=320)
    plot(fig, "e_cust")
    top = cust.sort_values("ing", ascending=False)
    share10 = top["ing"].head(int(np.ceil(len(top) * 0.1))).sum() / top["ing"].sum() * 100 if len(top) else 0
    st.caption(f"El 10 % de los clientes con más ingreso concentra el {fmt_pct(share10)} del ingreso identificado.")
with c4:
    ctry = Lf.groupby("Country")["Revenue"].sum().sort_values(ascending=False)
    top_c = ctry.head(8)
    other = ctry.iloc[8:].sum()
    serie = pd.concat([top_c, pd.Series({"Otros países": other})]) if other else top_c
    fig = go.Figure(go.Bar(y=serie.index, x=serie.values, orientation="h", marker_cornerradius=3,
                           marker_color=[ACCENT] * len(top_c) + ([NEUTRAL] if other else []),
                           hovertemplate="%{y}: £ %{x:,.0f}<extra></extra>"))
    fig.update_layout(title="Ingreso registrado por país", xaxis_title="£", height=320, yaxis=dict(autorange="reversed"))
    plot(fig, "e_ctry")

c5, c6 = st.columns(2)
with c5:
    fig = go.Figure()
    fig.add_bar(x=m["month"], y=m["cancel_invoices"], marker_color="#f47230", marker_cornerradius=3, name="Facturas canceladas",
                hovertemplate="%{x|%b %Y}<br>%{y:,} cancelaciones<extra></extra>")
    fig.update_layout(title="Facturas de cancelación por mes", yaxis_title="Facturas", height=320)
    plot(fig, "e_canc")
with c6:
    sizes = If["line_count"].clip(upper=If["line_count"].quantile(0.99))
    fig = go.Figure(go.Histogram(x=sizes, nbinsx=60, marker_color=SEQ[2],
                                 hovertemplate="%{x} líneas<br>%{y:,} facturas<extra></extra>"))
    fig.update_layout(title="Líneas por factura (hasta el percentil 99)", xaxis_title="Líneas", yaxis_title="Facturas",
                      height=320, bargap=0.05)
    plot(fig, "e_lines")

note("Las distribuciones tienen colas largas: la mayoría de facturas son pequeñas, pero unas pocas son muy grandes. "
     "Esta forma explica por qué los métodos que comparan cada factura con todo el conjunto (Isolation Forest, z "
     "modificado) se concentran en las facturas de mayor tamaño.")
