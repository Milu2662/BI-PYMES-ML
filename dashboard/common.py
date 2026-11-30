"""Funciones compartidas por las páginas del tablero."""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src import data_service as ds  # noqa: E402
from src.visualization import CSS, kpi_html, register_template  # noqa: E402

register_template()

DISCLAIMER = ("Una factura marcada es una alerta para revisión, no un error confirmado. "
              "El tablero no elimina ni modifica registros.")


def page_header(title: str, subtitle: str) -> None:
    st.markdown(CSS, unsafe_allow_html=True)
    st.title(title)
    st.markdown(f'<div class="page-sub">{subtitle}</div>', unsafe_allow_html=True)


def kpi_row(items: list[tuple]) -> None:
    cols = st.columns(len(items))
    for col, it in zip(cols, items):
        label, value = it[0], it[1]
        sub = it[2] if len(it) > 2 else ""
        accent = it[3] if len(it) > 3 else False
        help_ = it[4] if len(it) > 4 else ""
        col.markdown(kpi_html(label, value, sub, accent, help_), unsafe_allow_html=True)


def note(html: str) -> None:
    st.markdown(f'<div class="note">{html}</div>', unsafe_allow_html=True)


@st.cache_resource(show_spinner=False)
def _load(path_str: str, mtime: float) -> ds.Bundle:
    return ds.build_bundle(Path(path_str))


def current_source() -> Path | None:
    p = st.session_state.get("source_path")
    if p and Path(p).exists():
        return Path(p)
    if ds.DEFAULT_XLSX.exists():
        return ds.DEFAULT_XLSX
    return None


def get_bundle() -> ds.Bundle:
    """Devuelve los datos cargados o detiene la página con instrucciones."""
    src = current_source()
    if src is None:
        st.warning("No hay datos cargados. Ve a la página Inicio y datos para cargar el Excel de Online Retail II.")
        st.stop()
    with st.spinner("Procesando el archivo (la primera vez tarda cerca de un minuto)..."):
        return _load(str(src), src.stat().st_mtime)


def plot(fig, key: str | None = None) -> None:
    st.plotly_chart(fig, width="stretch", key=key,
                    config={"displaylogo": False, "modeBarButtonsToRemove": ["lasso2d", "select2d"]})
