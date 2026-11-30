import warnings

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.common import page_header, kpi_row, note, get_bundle, plot
from src import official_results as off
from src.anomaly_detection import fit_isolation_forest, fit_local_outlier_factor, statistical_baseline
from src.kpi_calculation import kpi_sensitivity
from src.visualization import fmt_int, fmt_num, fmt_pct, fmt_money, METHOD_COLORS, NEUTRAL_LIGHT

warnings.filterwarnings("ignore", message="Duplicate values are leading")
page_header("Sensibilidad de indicadores de negocio",
            "Cuánto cambian siete indicadores cuando se excluyen, como escenario hipotético, las facturas marcadas.")
b = get_bundle()
K = off.KPI_SENSITIVITY
M = ["Isolation Forest", "LOF", "Z modificado"]

c1, c2 = st.columns(2)
c1.markdown('<div class="callout"><div class="big">3 % de las facturas = 23,0 % del ingreso</div>'
            'Las 900 facturas que marca Isolation Forest en la muestra de 30.000 concentran el 23,0 % del ingreso '
            'registrado y el 25,8 % de la cantidad vendida.</div>', unsafe_allow_html=True)
c2.markdown('<div class="callout orange"><div class="big">3 % de las facturas = 2,3 % del ingreso</div>'
            'Las 900 facturas que marca LOF, la misma cantidad, mueven el ingreso solo un 2,3 %. '
            'El z modificado, que marca el 40 % de la muestra, lo mueve un 62,1 %.</div>', unsafe_allow_html=True)
st.write("")
st.markdown('<span class="badge-off">RESULTADOS OFICIALES</span> <span class="tag">Muestra de 30.000 facturas sin alterar</span>'
            '<span class="tag">Semilla 42</span><span class="tag">9 variables</span>', unsafe_allow_html=True)

long = K.melt(id_vars=["kpi", "kpi_es"], value_vars=M, var_name="method", value_name="pct")
fig = go.Figure()
for m in M:
    d = long[long.method == m]
    fig.add_bar(y=d["kpi_es"], x=d["pct"], name=m, orientation="h", marker_color=METHOD_COLORS[m], marker_cornerradius=3,
                hovertemplate="%{y}<br>" + m + ": %{x:.1f} %<extra></extra>")
fig.update_layout(barmode="group", title="Cambio porcentual de cada indicador al excluir las facturas marcadas",
                  xaxis_title="% de cambio frente al valor con todas las facturas", height=470,
                  yaxis=dict(autorange="reversed"), bargap=0.2, bargroupgap=0.08)
plot(fig, "k_main")

st.dataframe(K.rename(columns={"kpi_es": "Indicador"}).drop(columns="kpi"), hide_index=True, width="stretch",
             column_config={m: st.column_config.NumberColumn(format="%.1f %%") for m in M})


@st.cache_data(show_spinner=False)
def sample_sensitivity(sha: str) -> pd.DataFrame:
    """Recalcula la sensibilidad con la configuración del artículo para obtener los valores absolutos."""
    inv = b.invoices[["InvoiceNo", "line_count", "total_quantity", "mean_quantity", "mean_unit_price", "total_revenue",
                      "revenue_abs", "min_unit_price", "max_unit_price", "cancellation_line_share",
                      "invoice_date", "customer_id", "country", "invoice_month"]]
    sample = inv.sample(n=min(30000, len(inv)), random_state=42).reset_index(drop=True)
    lines = b.lines[b.lines["InvoiceNo"].astype(str).isin(set(sample["InvoiceNo"].astype(str)))]
    _, a, _ = fit_isolation_forest(sample, 0.03, 42)
    _, c, _ = fit_local_outlier_factor(sample, 0.03, 20)
    d, _ = statistical_baseline(sample, threshold=3.5)
    return pd.concat([kpi_sensitivity(lines, a, "if_anomaly", "Isolation Forest"),
                      kpi_sensitivity(lines, c, "lof_anomaly", "LOF"),
                      kpi_sensitivity(lines, d, "baseline_anomaly", "Z modificado")], ignore_index=True)


st.subheader("Valores absolutos por indicador")
st.caption("Valores recalculados con el código del repositorio y la misma configuración (muestra de 30.000, semilla 42). "
           "Los porcentajes coinciden con los oficiales.")
with st.spinner("Calculando los escenarios..."):
    sens = sample_sensitivity(b.sha256)

def compare_chart(kpi: str, title: str, money=False, key=""):
    d = sens[sens.kpi == kpi]
    full = d["observed_all_records"].iloc[0]
    xs = ["Todas", "Sin IF", "Sin LOF", "Sin Z mod."]
    ys = [full] + d.set_index("scenario").loc[M, "hypothetical_after_exclusion"].tolist()
    colors = [NEUTRAL_LIGHT] + [METHOD_COLORS[m] for m in M]
    txt = [fmt_money(v) if money else fmt_int(v) for v in ys]
    fig = go.Figure(go.Bar(x=xs, y=ys, marker_color=colors, marker_cornerradius=3, text=txt, textposition="outside",
                           cliponaxis=False, hovertemplate="%{x}: %{y:,.0f}<extra></extra>"))
    fig.update_layout(title=title, height=300, yaxis=dict(range=[0, full * 1.18]), margin=dict(t=48))
    plot(fig, key)

r1 = st.columns(3)
with r1[0]:
    compare_chart("recorded_revenue", "Ingreso registrado (£)", money=True, key="k_rev")
with r1[1]:
    compare_chart("quantity_sum", "Cantidad total", key="k_qty")
with r1[2]:
    compare_chart("invoices", "Facturas", key="k_inv")
r2 = st.columns(3)
with r2[0]:
    compare_chart("customers", "Clientes", key="k_cust")
with r2[1]:
    compare_chart("cancellation_lines", "Líneas de cancelación", key="k_canc")
with r2[2]:
    compare_chart("records", "Líneas de transacción", key="k_rec")

with st.expander("Tabla completa de escenarios"):
    t = sens.copy()
    t["Indicador"] = t["kpi"].map(off.KPI_LABELS)
    t = t[["scenario", "Indicador", "flagged_invoices", "observed_all_records", "hypothetical_after_exclusion",
           "difference", "difference_pct_of_observed"]].rename(columns={
        "scenario": "Método", "flagged_invoices": "Facturas marcadas", "observed_all_records": "Con todas",
        "hypothetical_after_exclusion": "Sin marcadas", "difference": "Diferencia", "difference_pct_of_observed": "Cambio %"})
    st.dataframe(t, hide_index=True, width="stretch",
                 column_config={"Cambio %": st.column_config.NumberColumn(format="%.1f %%")})

note("<b>Lectura gerencial.</b> Con el mismo número de alertas, un gerente que excluya las facturas de Isolation "
     "Forest vería un negocio con un ingreso 23 % menor; si usa las de LOF, el ingreso casi no cambia. La elección "
     "del detector cambia la lectura de los indicadores. Por eso las alertas se revisan con el contexto del código "
     "de producto y del tipo de factura, en lugar de borrarlas. <br><br><b>Importante.</b> Este cálculo mide cuánto "
     "pesan las facturas marcadas en cada indicador. No demuestra que esas facturas sean incorrectas.")
