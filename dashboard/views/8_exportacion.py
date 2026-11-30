import io

import pandas as pd
import streamlit as st

from dashboard.common import page_header, note, get_bundle, ds
from src import official_results as off
from src.visualization import fmt_int

page_header("Descargas", "Datos procesados, detecciones y resultados en CSV o Excel.")
b = get_bundle()
I, L = b.invoices, b.lines

note("Los archivos se generan en el momento a partir del archivo activo. Las cifras oficiales del artículo se "
     "descargan aparte y no se mezclan con las ejecuciones interactivas.")
st.write("")

BASE = ["InvoiceNo", "invoice_date", "customer_id", "country", "invoice_month", "line_count", "total_quantity",
        "mean_quantity", "mean_unit_price", "total_revenue", "revenue_abs", "min_unit_price", "max_unit_price",
        "cancellation_line_share"]
ENR = BASE + ["special_line_share", "invoice_type", "is_cancellation_invoice"] + \
    [c for c in I.columns if c.startswith("share_")]
FLAGS = ["InvoiceNo", "invoice_type", "if_flag", "if_score", "if_enr_flag", "lof_flag", "lof_score", "mad_flag",
         "mad_score", "n_methods"]


def csv(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8-sig")


def excel(sheets: dict) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="xlsxwriter") as w:
        for name, df in sheets.items():
            df.to_excel(w, sheet_name=name[:31], index=False)
    return buf.getvalue()


@st.cache_data(show_spinner=False)
def cached_csv(name: str, sha: str, _fn) -> bytes:
    return csv(_fn())


@st.cache_data(show_spinner=False)
def cached_xlsx(name: str, sha: str, _fn) -> bytes:
    return excel({name: _fn()})


quality = pd.DataFrame([{"dimension": k, "valor": v} for k, v in b.quality.items() if k != "audit"] +
                       [{"dimension": k, "valor": v} for k, v in b.checks.items()])
items = [
    ("Variables por factura (base)", "variables_factura_base", lambda: I[BASE]),
    ("Variables por factura (enriquecidas)", "variables_factura_enriquecidas", lambda: I[ENR]),
    ("Marcas de los tres métodos (configuración del artículo)", "marcas_metodos_conjunto_completo", lambda: I[FLAGS]),
    ("Facturas marcadas por Isolation Forest", "marcadas_isolation_forest", lambda: I.loc[I.if_flag == 1, BASE + ["if_score"]]),
    ("Facturas marcadas por LOF", "marcadas_lof", lambda: I.loc[I.lof_flag == 1, BASE + ["lof_score"]]),
    ("Facturas marcadas por z modificado", "marcadas_z_modificado", lambda: I.loc[I.mad_flag == 1, BASE + ["mad_score"]]),
    ("Reporte de calidad", "reporte_calidad", lambda: quality),
    ("Perfil por columna", "perfil_columnas", lambda: b.profile.reset_index(names="columna")),
    ("Evaluación sintética oficial", "evaluacion_sintetica_oficial", lambda: off.SYNTHETIC),
    ("Sensibilidad de indicadores oficial", "sensibilidad_indicadores_oficial", lambda: off.KPI_SENSITIVITY),
]

for label, fname, fn in items:
    c1, c2, c3 = st.columns([3, 1, 1])
    df = fn()
    c1.markdown(f"**{label}**  \n<span style='color:#444444;font-size:.85rem'>{fmt_int(len(df))} filas, "
                f"{len(df.columns)} columnas</span>", unsafe_allow_html=True)
    c2.download_button("CSV", cached_csv(fname, b.sha256, fn), f"{fname}.csv", "text/csv", key=f"c_{fname}",
                       width="stretch")
    if len(df) <= 25000:
        c3.download_button("Excel", cached_xlsx(fname, b.sha256, fn), f"{fname}.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key=f"x_{fname}",
                           width="stretch")

st.divider()
st.markdown("**Líneas procesadas (1.067.371 filas)**")
st.caption("Archivo grande (unos 100 MB en CSV). Se prepara solo cuando lo pides.")
if st.button("Preparar CSV de líneas procesadas"):
    with st.spinner("Generando..."):
        st.session_state["lines_csv"] = csv(L)
if "lines_csv" in st.session_state:
    st.download_button("Descargar líneas procesadas", st.session_state["lines_csv"], "lineas_procesadas.csv", "text/csv")

st.divider()
st.markdown("**Libro de resultados oficiales**")
st.download_button("Excel con todas las tablas del artículo", excel({
    "calidad": pd.DataFrame([off.QUALITY]), "conjunto_completo": pd.DataFrame([off.FULL_DATASET]),
    "composicion": off.COMPOSITION, "evaluacion_sintetica": off.SYNTHETIC, "sensibilidad_kpi": off.KPI_SENSITIVITY}),
    "resultados_oficiales_articulo.xlsx", type="primary")

runs = st.session_state.get("runs", [])
if runs:
    st.divider()
    st.markdown(f"**Ejecuciones interactivas de esta sesión ({len(runs)})**")
    allr = pd.concat([r["result"].assign(method=r["method"], features=r["feature_set"], scope=r["scope"],
                                         contamination=r["contamination"], threshold=r["threshold"],
                                         n_neighbors=r["n_neighbors"], created=r["created"]) for r in runs])
    st.download_button("CSV con todas las ejecuciones", csv(allr), "ejecuciones_interactivas.csv", "text/csv")
