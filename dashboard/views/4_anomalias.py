import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.common import page_header, kpi_row, note, get_bundle, plot, DISCLAIMER
from src.anomaly_service import FEATURE_SETS, FEATURE_LABELS, run_detector
from src.visualization import fmt_int, fmt_num, fmt_pct, fmt_money, METHOD_COLORS, NEUTRAL, NEUTRAL_LIGHT

page_header("Detección de anomalías", "Isolation Forest, LOF y z modificado con MAD aplicados a las 53.628 facturas.")
b = get_bundle()
I = b.invoices

COLS = ["InvoiceNo", "line_count", "total_quantity", "mean_unit_price", "total_revenue", "revenue_abs",
        "cancellation_line_share", "invoice_type_es"]
NAMES = {"InvoiceNo": "Factura", "line_count": "Líneas", "total_quantity": "Cantidad total",
         "mean_unit_price": "Precio unitario medio", "total_revenue": "Ingreso total", "revenue_abs": "Ingreso absoluto",
         "cancellation_line_share": "Prop. cancelación", "invoice_type_es": "Tipo de factura",
         "score": "Puntaje", "method": "Método", "otros": "También marcada por"}
COLFMT = {"Ingreso total": st.column_config.NumberColumn(format="£ %.2f"),
          "Ingreso absoluto": st.column_config.NumberColumn(format="£ %.2f"),
          "Precio unitario medio": st.column_config.NumberColumn(format="£ %.2f"),
          "Prop. cancelación": st.column_config.ProgressColumn(min_value=0, max_value=1, format="%.2f"),
          "Puntaje": st.column_config.NumberColumn(format="%.3f")}

tab_art, tab_run = st.tabs(["Configuración del artículo", "Ejecución interactiva"])

# ------------------------------------------------------------------ artículo
with tab_art:
    st.markdown('<span class="badge-off">CONFIGURACIÓN DEL ARTÍCULO</span> '
                '<span class="tag">IF: 300 árboles, 9 variables</span><span class="tag">LOF: 20 vecinos, 14 variables</span>'
                '<span class="tag">Z modificado: umbral 3,5, 14 variables</span><span class="tag">Contaminación 3 %</span>',
                unsafe_allow_html=True)
    st.write("")
    n = len(I)
    flags = {"Isolation Forest": I["if_flag"], "LOF": I["lof_flag"], "Z modificado": I["mad_flag"]}
    kpi_row([
        ("Facturas analizadas", fmt_int(n), "conjunto completo", True),
        ("Isolation Forest", fmt_int(flags["Isolation Forest"].sum()), fmt_pct(flags["Isolation Forest"].mean() * 100) + " de alertas"),
        ("LOF", fmt_int(flags["LOF"].sum()), fmt_pct(flags["LOF"].mean() * 100) + " de alertas"),
        ("Z modificado", fmt_int(flags["Z modificado"].sum()), fmt_pct(flags["Z modificado"].mean() * 100) + " de alertas"),
        ("Marcadas por los tres", fmt_int((I["n_methods"] == 3).sum()), "coincidencia total"),
    ])
    st.write("")

    c1, c2 = st.columns(2)
    with c1:
        counts = I["n_methods"].value_counts().reindex([0, 1, 2, 3], fill_value=0)
        fig = go.Figure(go.Bar(x=["Ninguno", "Uno", "Dos", "Tres"], y=counts.values, marker_cornerradius=3,
                               marker_color=[NEUTRAL_LIGHT, "#9dc8f7", "#338ced", "#0e3d7e"],
                               text=[fmt_int(v) for v in counts.values], textposition="outside", cliponaxis=False,
                               hovertemplate="%{x}: %{y:,} facturas<extra></extra>"))
        fig.update_layout(title="Facturas según cuántos métodos las marcan", yaxis_title="Facturas", height=340)
        plot(fig, "a_agree")
    with c2:
        names = list(flags)
        mat = np.array([[int(((flags[a] == 1) & (flags[c] == 1)).sum()) for c in names] for a in names])
        fig = go.Figure(go.Heatmap(z=mat, x=names, y=names, colorscale=[[0, "#eef5fd"], [1, "#0e3d7e"]],
                                   showscale=False, text=[[fmt_int(v) for v in r] for r in mat], texttemplate="%{text}",
                                   hovertemplate="%{y} y %{x}: %{z:,} facturas<extra></extra>", xgap=2, ygap=2))
        fig.update_layout(title="Facturas marcadas en común entre métodos", height=340, yaxis=dict(autorange="reversed"))
        plot(fig, "a_overlap")

    method = st.radio("Método para el detalle", list(flags), horizontal=True, key="a_method")
    key = {"Isolation Forest": "if", "LOF": "lof", "Z modificado": "mad"}[method]
    color = METHOD_COLORS[method]
    flag, score = I[f"{key}_flag"], I[f"{key}_score"]

    c3, c4 = st.columns(2)
    with c3:
        s = score.clip(upper=score.quantile(0.995))
        fig = go.Figure()
        fig.add_histogram(x=s[flag == 0], name="No marcadas", marker_color=NEUTRAL_LIGHT, nbinsx=80)
        fig.add_histogram(x=s[flag == 1], name="Marcadas", marker_color=color, nbinsx=80)
        fig.update_layout(barmode="overlay", title=f"Distribución de puntajes: {method}", height=330,
                          xaxis_title="Puntaje (mayor = más atípica)", yaxis_title="Facturas", bargap=0.02)
        fig.update_traces(opacity=0.9)
        plot(fig, "a_scores")
    with c4:
        rate = I.groupby("invoice_type_es")[f"{key}_flag"].mean().reindex(
            ["Solo productos", "Mixta", "Solo códigos especiales"]).fillna(0) * 100
        fig = go.Figure(go.Bar(x=rate.index, y=rate.values, marker_color=color, marker_cornerradius=3,
                               text=[fmt_pct(v) for v in rate.values], textposition="outside", cliponaxis=False,
                               hovertemplate="%{x}: %{y:.1f} % marcadas<extra></extra>"))
        fig.update_layout(title="Tasa de alerta por tipo de factura", yaxis_title="% marcadas", height=330)
        plot(fig, "a_type")

    st.markdown("**Facturas marcadas frente a no marcadas** (medianas)")
    comp_vars = ["line_count", "total_quantity", "mean_unit_price", "revenue_abs"]
    g = I.groupby(flag)[comp_vars].median().rename(index={0: "No marcadas", 1: "Marcadas"})
    canc = I.groupby(flag)["is_cancellation_invoice"].mean().rename(index={0: "No marcadas", 1: "Marcadas"}) * 100
    items = [(FEATURE_LABELS[v], fmt_num(g.loc["Marcadas", v], 2 if "price" in v else 0),
              f"{fmt_num(g.loc['No marcadas', v], 2 if 'price' in v else 0)} en las no marcadas") for v in comp_vars]
    items.append(("Cancelaciones", fmt_pct(canc.loc["Marcadas"]), f"{fmt_pct(canc.loc['No marcadas'])} en las no marcadas"))
    kpi_row(items)
    st.write("")

    samp = I.sample(min(8000, len(I)), random_state=1)
    marked = I[flag == 1]
    fig = go.Figure()
    fig.add_scattergl(x=samp["line_count"], y=samp["revenue_abs"], mode="markers", name="Muestra de no marcadas",
                      marker=dict(size=5, color=NEUTRAL_LIGHT), hoverinfo="skip")
    fig.add_scattergl(x=marked["line_count"], y=marked["revenue_abs"], mode="markers", name="Marcadas",
                      marker=dict(size=7, color=color, line=dict(width=1, color="white")),
                      customdata=marked[["InvoiceNo", "invoice_type_es"]],
                      hovertemplate="Factura %{customdata[0]}<br>%{customdata[1]}<br>%{x} líneas, £ %{y:,.0f}<extra></extra>")
    fig.update_layout(title="Tamaño de la factura frente a su ingreso absoluto", height=400,
                      xaxis=dict(type="log", title="Líneas (escala log)"), yaxis=dict(type="log", title="£ ingreso absoluto (escala log)"))
    plot(fig, "a_scatter")

    st.markdown(f"**Facturas marcadas por {method}**")
    fc1, fc2, fc3 = st.columns([2, 2, 1])
    with fc1:
        q = st.text_input("Buscar factura", placeholder="Ej. 537632 o C5", key="a_q")
    with fc2:
        types = st.multiselect("Tipo de factura", ["Solo productos", "Mixta", "Solo códigos especiales"], key="a_types", placeholder="Todos")
    with fc3:
        only_c = st.checkbox("Solo cancelaciones", key="a_c")
    t = I.loc[flag == 1, COLS].copy()
    t["score"] = score[flag == 1]
    other_m = [m for m in flags if m != method]
    t["otros"] = [", ".join(o) or "-" for o in zip(*[
        np.where(flags[m].loc[t.index] == 1, m, "") for m in other_m])]
    t["otros"] = t["otros"].str.strip(", ").replace("", "-")
    if q:
        t = t[t["InvoiceNo"].astype(str).str.contains(q.strip(), case=False)]
    if types:
        t = t[t["invoice_type_es"].isin(types)]
    if only_c:
        t = t[t["InvoiceNo"].astype(str).str.startswith("C")]
    t = t.sort_values("score", ascending=False).rename(columns=NAMES)
    st.caption(f"{fmt_int(len(t))} facturas. Haz clic en un encabezado para ordenar.")
    st.dataframe(t, hide_index=True, width="stretch", height=380, column_config=COLFMT)
    st.info(DISCLAIMER)

# ------------------------------------------------------------------ interactiva
with tab_run:
    st.markdown('<span class="badge-run">EJECUCIÓN INTERACTIVA</span> Estos resultados no reemplazan las cifras del '
                'artículo. Se guardan solo en esta sesión y se pueden descargar.', unsafe_allow_html=True)
    st.write("")
    with st.form("run_form"):
        r1, r2, r3 = st.columns(3)
        with r1:
            m = st.selectbox("Algoritmo", ["Isolation Forest", "LOF", "Z modificado"])
            fs = st.selectbox("Variables", list(FEATURE_SETS))
        with r2:
            cont = st.slider("Contaminación (IF y LOF)", 0.01, 0.15, 0.03, 0.01,
                             help="Porcentaje de facturas que el método debe marcar. No aplica al z modificado.")
            thr = st.slider("Umbral del z modificado", 2.0, 8.0, 3.5, 0.5)
        with r3:
            k = st.slider("Vecinos (LOF)", 5, 100, 20, 5)
            trees = st.select_slider("Árboles (IF)", [100, 200, 300, 500], value=300)
        scope = st.radio("Facturas", ["Todas", "Solo productos", "Sin cancelaciones"], horizontal=True)
        go_run = st.form_submit_button("Ejecutar detección", type="primary")
    if go_run:
        data = I
        if scope == "Solo productos":
            data = I[I["invoice_type"] == "STANDARD_ONLY"]
        elif scope == "Sin cancelaciones":
            data = I[~I["is_cancellation_invoice"]]
        data = data.reset_index(drop=True)
        with st.spinner(f"Ejecutando {m} sobre {fmt_int(len(data))} facturas..."):
            run = run_detector(data, m, FEATURE_SETS[fs], cont, k, thr, trees)
        run["scope"], run["feature_set"] = scope, fs
        st.session_state.setdefault("runs", []).append(run)

    runs = st.session_state.get("runs", [])
    if not runs:
        st.caption("Configura los parámetros y pulsa Ejecutar detección.")
    else:
        run = runs[-1]
        res = run["result"].merge(I[COLS + ["is_cancellation_invoice"]], on="InvoiceNo", how="left")
        params = (f"{run['feature_set']}, contaminación {fmt_num(run['contamination'], 2)}" if run["method"] != "Z modificado"
                  else f"{run['feature_set']}, umbral {fmt_num(run['threshold'], 1)}")
        if run["method"] == "LOF":
            params += f", {run['n_neighbors']} vecinos"
        if run["method"] == "Isolation Forest":
            params += f", {run['n_estimators']} árboles"
        st.markdown(f"Última ejecución: **{run['method']}** ({params}), facturas: {run['scope'].lower()}, {run['created']}.")
        kpi_row([
            ("Facturas analizadas", fmt_int(len(res)), "", True),
            ("Facturas marcadas", fmt_int(res["flag"].sum()), fmt_pct(res["flag"].mean() * 100)),
            ("Ingreso de las marcadas", fmt_money(res.loc[res.flag == 1, "total_revenue"].sum()),
             fmt_pct(res.loc[res.flag == 1, "total_revenue"].sum() / res["total_revenue"].sum() * 100) + " del total"),
            ("Cancelaciones entre marcadas", fmt_pct(res.loc[res.flag == 1, "is_cancellation_invoice"].mean() * 100), ""),
        ])
        col = METHOD_COLORS[run["method"]]
        s = res["score"].clip(upper=res["score"].quantile(0.995))
        fig = go.Figure()
        fig.add_histogram(x=s[res.flag == 0], name="No marcadas", marker_color=NEUTRAL_LIGHT, nbinsx=80)
        fig.add_histogram(x=s[res.flag == 1], name="Marcadas", marker_color=col, nbinsx=80)
        fig.update_layout(barmode="overlay", title="Distribución de puntajes de la ejecución", height=320,
                          xaxis_title="Puntaje", yaxis_title="Facturas")
        plot(fig, "run_hist")
        tt = res[res.flag == 1].sort_values("score", ascending=False)[COLS + ["score"]].rename(columns=NAMES)
        st.dataframe(tt, hide_index=True, width="stretch", height=320, column_config=COLFMT)
        st.download_button("Descargar facturas marcadas (CSV)", tt.to_csv(index=False).encode("utf-8-sig"),
                           f"ejecucion_{run['method'].replace(' ', '_').lower()}.csv", "text/csv")
        if len(runs) > 1:
            with st.expander(f"Ejecuciones de esta sesión ({len(runs)})"):
                st.dataframe(pd.DataFrame([{
                    "Hora": r["created"], "Método": r["method"], "Variables": r["feature_set"], "Facturas": r["scope"],
                    "Contaminación": r["contamination"], "Umbral": r["threshold"], "Vecinos": r["n_neighbors"],
                    "Marcadas": int(r["result"]["flag"].sum())} for r in runs]), hide_index=True, width="stretch")
        st.info(DISCLAIMER)
