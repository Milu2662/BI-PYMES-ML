import warnings

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.common import page_header, kpi_row, note, get_bundle, plot, ds
from src import official_results as off
from src.visualization import fmt_int, fmt_num, METHOD_COLORS, NEUTRAL

warnings.filterwarnings("ignore", message="Duplicate values are leading")
page_header("Evaluación de modelos", "Desempeño de los tres detectores frente a 900 alteraciones sintéticas en 30.000 facturas.")

tab_off, tab_new = st.tabs(["Resultados oficiales del artículo", "Nueva evaluación (interactiva)"])

S = off.SYNTHETIC.copy()
methods = S[S.method != "Azar (valor esperado)"]
rand_f1 = float(S.loc[S.method == "Azar (valor esperado)", "f1"].iloc[0])

with tab_off:
    st.markdown('<span class="badge-off">Resultados oficiales</span> <span class="tag">Muestra de 30.000 facturas</span>'
                '<span class="tag">900 alteradas (3 %)</span><span class="tag">Semilla 42</span><span class="tag">9 variables</span>',
                unsafe_allow_html=True)
    st.write("")
    kpi_row([
        ("Mejor F1", "LOF " + fmt_num(0.196, 3), "6,5 veces el azar", True),
        ("Isolation Forest", "F1 " + fmt_num(0.041, 3), "apenas sobre el azar (0,030)"),
        ("Z modificado", "Exhaustividad " + fmt_num(0.813, 3), "pero precisión de 0,059"),
        ("Alteraciones encontradas", "LOF 176 de 900", "IF 37, z modificado 732"),
    ])
    st.write("")

    cols = st.columns(3)
    for col, (metric, title) in zip(cols, [("precision", "Precisión"), ("recall", "Exhaustividad"), ("f1", "F1")]):
        with col:
            fig = go.Figure(go.Bar(x=methods["method"].str.replace(" (MAD)", "", regex=False), y=methods[metric],
                                   marker_color=[METHOD_COLORS[m] for m in methods["method"]], marker_cornerradius=3,
                                   text=[fmt_num(v, 3) for v in methods[metric]], textposition="outside", cliponaxis=False,
                                   hovertemplate="%{x}: %{y:.3f}<extra></extra>"))
            fig.add_hline(y=0.030, line_dash="dash", line_color="#444444",
                          annotation_text="azar 0,030", annotation_position="top right",
                          annotation_font=dict(size=11, color="#444444"))
            fig.update_layout(title=title, yaxis=dict(range=[0, 0.95]), height=330, showlegend=False)
            plot(fig, f"ev_{metric}")

    c1, c2 = st.columns([1.2, 1])
    with c1:
        fig = go.Figure()
        fig.add_bar(x=methods["method"], y=methods["tp"], name="Verdaderos positivos", marker_color="#333333",
                    hovertemplate="%{x}<br>%{y:,} alteradas encontradas<extra></extra>")
        fig.add_bar(x=methods["method"], y=methods["fp"], name="Falsos positivos", marker_color="#b5532a",
                    hovertemplate="%{x}<br>%{y:,} alertas sin alteración<extra></extra>")
        fig.update_layout(barmode="group", title="Alertas correctas e incorrectas", yaxis=dict(type="log", title="Facturas (escala log)"),
                          height=340)
        plot(fig, "ev_tpfp")
    with c2:
        ratio = methods.assign(veces=methods["f1"] / rand_f1)
        fig = go.Figure(go.Bar(y=ratio["method"], x=ratio["veces"], orientation="h", marker_cornerradius=3,
                               marker_color=[METHOD_COLORS[m] for m in ratio["method"]],
                               text=[fmt_num(v, 1) + " ×" for v in ratio["veces"]], textposition="outside", cliponaxis=False,
                               hovertemplate="%{y}: F1 %{x:.1f} veces el azar<extra></extra>"))
        fig.add_vline(x=1, line_dash="dash", line_color="#444444")
        fig.update_layout(title="F1 frente al resultado esperado del azar", xaxis_title="Veces el F1 del azar",
                          height=340, yaxis=dict(autorange="reversed"), margin=dict(r=50))
        plot(fig, "ev_ratio")

    t = S.rename(columns={"method": "Método", "precision": "Precisión", "recall": "Exhaustividad", "f1": "F1",
                          "tp": "VP", "fp": "FP"})
    st.dataframe(t, hide_index=True, width="stretch",
                 column_config={c: st.column_config.NumberColumn(format="%.3f") for c in ["Precisión", "Exhaustividad", "F1"]})

    note("<b>Por qué LOF fue el mejor.</b> LOF compara cada factura con sus vecinas más parecidas. Una factura pequeña "
         "multiplicada por 8 queda lejos de las facturas pequeñas, aunque no sea extrema frente a todo el conjunto. "
         "<br><br><b>Por qué Isolation Forest quedó cerca del azar.</b> El conjunto ya tiene muchas facturas reales "
         "muy extremas (ajustes manuales de más de 10.000 libras, pedidos de más de 70.000 unidades). Con una "
         "contaminación fija del 3 %, el modelo gasta casi todas sus alertas en ellas y una factura común alterada "
         "sigue dentro del rango. <br><br><b>Por qué el z modificado marca tanto.</b> Basta con que una de las "
         "variables pase el umbral de 3,5 para marcar la factura, y en variables de cola larga eso pasa con muchas "
         "facturas grandes. <br><br>En IF y LOF la precisión y la exhaustividad son iguales porque ambos marcan "
         "exactamente 900 facturas, el mismo número de facturas alteradas.")

    rep = ds.ROOT / "results" / "reproduction" / "comparison_with_official.csv"
    if rep.exists():
        with st.expander("Verificación: reproducción de las cifras con el código del repositorio"):
            r = pd.read_csv(rep)
            st.caption(f"Coinciden {int(r.coincide.sum())} de {len(r)} cifras. Generado con scripts_reproduce_article_results.py.")
            st.dataframe(r, hide_index=True, width="stretch")

with tab_new:
    st.markdown('<span class="badge-run">Evaluación interactiva</span> Se calcula con otra semilla o tamaño de muestra. '
                'No modifica ni reemplaza los resultados oficiales.', unsafe_allow_html=True)
    st.write("")
    b = get_bundle()
    with st.form("ev_form"):
        c1, c2, c3 = st.columns(3)
        n = c1.select_slider("Facturas en la muestra", [5000, 10000, 20000, 30000], value=30000)
        seed = c2.number_input("Semilla", 0, 9999, 7)
        cont = c3.slider("Proporción alterada y contaminación", 0.01, 0.10, 0.03, 0.01)
        ok = st.form_submit_button("Ejecutar evaluación", type="primary")
    if ok:
        from src.experimental import run_comparison
        base = b.invoices[["InvoiceNo", "line_count", "total_quantity", "mean_quantity", "mean_unit_price", "total_revenue",
                           "revenue_abs", "min_unit_price", "max_unit_price", "cancellation_line_share"]]
        sample = base.sample(n=n, random_state=int(seed)).reset_index(drop=True)
        with st.spinner("Inyectando alteraciones y ejecutando los tres detectores..."):
            *_, metrics = run_comparison(sample, contamination=cont, random_state=int(seed))
        metrics["model"] = metrics["model"].replace({"Local Outlier Factor": "LOF", "Robust Z-score": "Z modificado"})
        st.session_state["ev_new"] = (n, int(seed), cont, metrics)
    if "ev_new" in st.session_state:
        n, seed, cont, metrics = st.session_state["ev_new"]
        st.markdown(f"Muestra de {fmt_int(n)} facturas, semilla {seed}, {fmt_num(cont * 100, 0)} % alteradas.")
        fig = go.Figure()
        for metric, name, col in [("precision", "Precisión", "#2f5d8c"), ("recall", "Exhaustividad", "#b5532a"), ("f1", "F1", "#1a1a1a")]:
            fig.add_bar(x=metrics["model"], y=metrics[metric], name=name, marker_color=col,
                        hovertemplate="%{x}<br>" + name + ": %{y:.3f}<extra></extra>")
        fig.add_hline(y=cont, line_dash="dash", line_color="#444444", annotation_text="F1 esperado al azar")
        fig.update_layout(barmode="group", title="Métricas de la evaluación interactiva", height=340)
        plot(fig, "ev_new")
        st.dataframe(metrics, hide_index=True, width="stretch")
