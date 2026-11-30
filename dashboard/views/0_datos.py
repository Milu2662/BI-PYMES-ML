import streamlit as st

from dashboard.common import page_header, note, current_source, get_bundle, ds
from src.preprocessing import download_online_retail_ii
from src.visualization import fmt_int

page_header("Inicio y datos", "Fuente de datos que usa el tablero y carga de un archivo propio.")

note("Este tablero acompaña el artículo <i>Detección no supervisada de facturas atípicas y sensibilidad "
     "de indicadores de negocio</i>. Usa el conjunto <b>Online Retail II</b> de la UCI (doi 10.24432/C5CG6D): "
     "1.067.371 líneas de una tienda en línea del Reino Unido entre diciembre de 2009 y diciembre de 2011. "
     "También acepta un Excel propio con las mismas columnas.")
st.write("")

src = current_source()
c1, c2 = st.columns([3, 2])
with c1:
    st.subheader("Archivo activo")
    if src is None:
        st.info("Todavía no hay un archivo. Usa una de las opciones de la derecha.")
    else:
        b = get_bundle()
        st.markdown(f"**{src.name}**")
        st.caption(f"SHA-256: `{b.sha256}`")
        st.markdown(f"{fmt_int(len(b.lines))} líneas, {fmt_int(len(b.invoices))} facturas, "
                    f"hojas: {', '.join(sorted(b.lines['SourceSheet'].unique()))}.")
        st.success("Datos listos. Usa el menú lateral para recorrer el análisis.")

with c2:
    st.subheader("Cambiar la fuente")
    up = st.file_uploader("Excel compatible con Online Retail II", type=["xlsx"],
                          help="Columnas: Invoice, StockCode, Description, Quantity, InvoiceDate, Price, Customer ID, Country.")
    if up is not None:
        data = up.getvalue()
        problems = ds.validate_excel(data)
        if problems:
            st.error("El archivo no tiene la estructura esperada:\n\n- " + "\n- ".join(problems))
        else:
            dest = ds.RAW / "uploads" / up.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            st.session_state["source_path"] = str(dest)
            st.success(f"Archivo validado y guardado como copia de trabajo en {dest.relative_to(ds.ROOT)}.")
            st.rerun()
    if st.button("Descargar Online Retail II desde la UCI", disabled=ds.DEFAULT_XLSX.exists()):
        with st.spinner("Descargando desde archive.ics.uci.edu..."):
            try:
                download_online_retail_ii(ds.RAW)
                st.session_state.pop("source_path", None)
                st.rerun()
            except Exception as exc:
                st.error(f"No fue posible descargar el archivo: {exc}. Descárgalo a mano y guárdalo en data/raw/.")
    if st.session_state.get("source_path"):
        if st.button("Volver al archivo de la UCI"):
            st.session_state.pop("source_path")
            st.rerun()
