"""Tablero BI-PYMES-ML.

Ejecutar desde la raíz del repositorio:
    streamlit run app.py
"""
from pathlib import Path

import streamlit as st

st.set_page_config(page_title="BI-PYMES-ML", page_icon="📊", layout="wide",
                   initial_sidebar_state="expanded")

V = Path(__file__).parent / "dashboard" / "views"

pages = {
    "Proyecto": [
        st.Page(V / "0_datos.py", title="Inicio y datos", icon=":material/upload_file:"),
        st.Page(V / "1_resumen.py", title="Resumen ejecutivo", icon=":material/dashboard:", default=True),
        st.Page(V / "2_calidad.py", title="Calidad de los datos", icon=":material/verified:"),
        st.Page(V / "3_exploracion.py", title="Análisis exploratorio", icon=":material/query_stats:"),
    ],
    "Detección y resultados": [
        st.Page(V / "4_anomalias.py", title="Detección de anomalías", icon=":material/radar:"),
        st.Page(V / "5_evaluacion.py", title="Evaluación de modelos", icon=":material/rule:"),
        st.Page(V / "6_indicadores.py", title="Sensibilidad de indicadores", icon=":material/trending_down:"),
    ],
    "Consulta": [
        st.Page(V / "7_facturas.py", title="Explorador de facturas", icon=":material/receipt_long:"),
        st.Page(V / "8_exportacion.py", title="Descargas", icon=":material/download:"),
    ],
}

with st.sidebar:
    st.markdown("### BI-PYMES-ML")
    st.caption("Calidad de datos, facturas atípicas y sensibilidad de indicadores sobre Online Retail II (UCI).")

nav = st.navigation(pages)

with st.sidebar:
    st.divider()
    st.caption("Universidad Distrital Francisco José de Caldas. Inteligencia de Negocios y Big Data, 2026.")
    st.caption("Las facturas marcadas son alertas para revisión, no errores confirmados.")

nav.run()
