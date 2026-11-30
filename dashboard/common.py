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
from src.visualization import CSS, kpi_html, kpi_table, register_template  # noqa: E402

register_template()

DISCLAIMER = ("Una factura marcada es una alerta para revisión, no un error confirmado. "
              "El tablero no elimina ni modifica registros.")


def page_header(title: str, subtitle: str) -> None:
    st.markdown(CSS, unsafe_allow_html=True)
    st.title(title)
    st.markdown(f'<div class="page-sub">{subtitle}</div>', unsafe_allow_html=True)


def kpi_row(items: list[tuple]) -> None:
    """Cifras principales en una tabla simple de dos columnas, sin recuadros."""
    half = (len(items) + 1) // 2
    cols = st.columns(2, gap="large") if len(items) > 3 else [st.container()]
    parts = [items[:half], items[half:]] if len(items) > 3 else [items]
    for col, part in zip(cols, parts):
        col.markdown(kpi_table(part), unsafe_allow_html=True)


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
