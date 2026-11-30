import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.common import page_header, kpi_row, note, get_bundle, plot, ds
from src.visualization import fmt_int, fmt_num, fmt_pct, ACCENT, SEQ, NEUTRAL, NEUTRAL_LIGHT
from src import official_results as off

page_header("Calidad de los datos", "Perfil de completitud, unicidad y validez. Ningún registro se elimina en esta etapa.")
b = get_bundle()
L, q, chk = b.lines, b.quality, b.checks
n = len(L)

kpi_row([
    ("Índice general", fmt_num(q["observed_quality_index"], 1), "sobre 100", True,
     "0,4 × completitud + 0,3 × unicidad + 0,3 × validez"),
    ("Completitud", fmt_num(q["completeness"], 3), "celdas con valor"),
    ("Unicidad", fmt_num(q["uniqueness"], 3), "1 menos la tasa de duplicados"),
    ("Validez", fmt_num(q["rule_based_validity"], 3), "valores que cumplen las reglas"),
    ("Duplicados exactos", fmt_int(chk["exact_duplicates"]), fmt_pct(chk["exact_duplicates"] / n * 100) + " de las líneas"),
])
st.write("")
kpi_row([
    ("Cantidades negativas", fmt_int(chk["quantity_negative"]), fmt_pct(chk["quantity_negative"] / n * 100) + " (devoluciones)"),
    ("Precios negativos", fmt_int(chk["price_negative"]), "ajustes de deuda incobrable"),
    ("Fechas inválidas", fmt_int(chk["invalid_dates"]), "no se pudieron leer"),
    ("Líneas de cancelación", fmt_int(chk["cancellation_invoices"]), "factura con prefijo C"),
    ("Sin identificador de cliente", fmt_int(L["CustomerID"].isna().sum()), fmt_pct(L["CustomerID"].isna().mean() * 100)),
])
st.write("")

c1, c2 = st.columns([1, 1.2])
with c1:
    prof = b.profile.copy()
    prof = prof.loc[[c for c in prof.index if c not in ("Revenue", "SourceSheet")]].sort_values("missing_pct")
    fig = go.Figure(go.Bar(y=prof.index, x=prof["missing_pct"], orientation="h", marker_cornerradius=3,
                           marker_color=[ACCENT if v > 0 else NEUTRAL_LIGHT for v in prof["missing_pct"]],
                           text=[fmt_pct(v, 2) for v in prof["missing_pct"]], textposition="outside", cliponaxis=False,
                           customdata=prof["missing_count"],
                           hovertemplate="%{y}<br>%{customdata:,} faltantes (%{x:.2f} %)<extra></extra>"))
    fig.update_layout(title="Valores faltantes por columna (%)", xaxis_title="% de líneas", height=380, margin=dict(r=70))
    plot(fig, "q_miss")
with c2:
    rules = ds.rule_validity_table(L, chk)
    fig = go.Figure()
    fig.add_bar(y=rules["regla"], x=rules["cumple"], name="Cumple", orientation="h", marker_color=ACCENT,
                hovertemplate="%{y}<br>Cumple: %{x:,}<extra></extra>")
    fig.add_bar(y=rules["regla"], x=rules["no_cumple"], name="No cumple", orientation="h", marker_color="#f47230",
                customdata=rules["pct_no_cumple"],
                hovertemplate="%{y}<br>No cumple: %{x:,} (%{customdata:.2f} %)<extra></extra>")
    fig.update_layout(barmode="stack", title="Líneas que cumplen y no cumplen cada regla", height=380,
                      xaxis_title="Líneas", yaxis=dict(autorange="reversed"))
    plot(fig, "q_rules")
    st.caption("Las dos últimas reglas describen el contexto comercial (devoluciones y cancelaciones). "
               "No cuentan como errores en el índice porque tienen significado de negocio.")

c3, c4 = st.columns([1, 1.2])
with c3:
    val = q["observed_quality_index"]
    fig = go.Figure(go.Indicator(mode="gauge+number", value=val, number=dict(suffix=" / 100", valueformat=".1f"),
                                 gauge=dict(axis=dict(range=[0, 100]), bar=dict(color=ACCENT, thickness=0.35),
                                            bgcolor="white", borderwidth=0,
                                            steps=[dict(range=[0, 100], color="#eef2f6")])))
    fig.update_layout(title="Índice general de calidad observada", height=300)
    plot(fig, "q_gauge")
with c4:
    contrib = pd.DataFrame({"dim": ["Completitud (40 %)", "Unicidad (30 %)", "Validez (30 %)"],
                            "aporte": [40 * q["completeness"], 30 * q["uniqueness"], 30 * q["rule_based_validity"]],
                            "max": [40, 30, 30]})
    fig = go.Figure()
    fig.add_bar(y=contrib["dim"], x=contrib["aporte"], orientation="h", name="Aporte al índice", marker_color=ACCENT,
                hovertemplate="%{y}: %{x:.2f} puntos<extra></extra>")
    fig.add_bar(y=contrib["dim"], x=contrib["max"] - contrib["aporte"], orientation="h", name="Puntos perdidos",
                marker_color="#f47230", hovertemplate="%{y}: %{x:.2f} puntos perdidos<extra></extra>")
    fig.update_layout(barmode="stack", title="Aporte de cada dimensión al índice", height=300, xaxis_title="Puntos",
                      yaxis=dict(autorange="reversed"))
    plot(fig, "q_contrib")

with st.expander("Perfil completo por columna"):
    p = b.profile.rename(columns={"dtype": "Tipo", "missing_count": "Faltantes", "missing_pct": "% faltante",
                                  "unique_count": "Valores únicos"})
    st.dataframe(p, width="stretch")

with st.expander("Comparación con las cifras del artículo"):
    rows = [
        ("Líneas", off.QUALITY["lines"], n),
        ("Duplicados exactos", off.QUALITY["exact_duplicates"], chk["exact_duplicates"]),
        ("Líneas con cantidad negativa", off.QUALITY["negative_quantity_lines"], chk["quantity_negative"]),
        ("Líneas sin cliente", off.QUALITY["missing_customer_lines"], int(L["CustomerID"].isna().sum())),
        ("Índice de calidad", off.QUALITY["quality_index"], round(q["observed_quality_index"], 1)),
    ]
    st.dataframe(pd.DataFrame(rows, columns=["Indicador", "Artículo", "Archivo activo"]), hide_index=True,
                 width="stretch")

note("<b>Un índice alto no significa datos sin problemas.</b> El índice mide celdas vacías, filas repetidas y "
     "valores imposibles. No mide si una factura es inusual para el negocio. Por ejemplo, un ajuste manual de "
     "25.111 libras es un valor válido para las reglas, pero cambia mucho el ingreso de un mes. Por eso el "
     "proyecto complementa el perfil de calidad con detección de facturas atípicas.")
