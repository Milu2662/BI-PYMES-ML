"""Cálculo de KPI y escenarios de sensibilidad sin alterar datos fuente.

La exclusión de facturas señaladas es únicamente un escenario hipotético de
sensibilidad; nunca implica corregir, borrar o invalidar transacciones.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


KPI_COLUMNS = [
    "records", "invoices", "customers", "recorded_revenue",
    "quantity_sum", "mean_unit_price", "cancellation_lines",
]


def _validate_lines(lines: pd.DataFrame) -> None:
    required = {"InvoiceNo", "CustomerID", "Revenue", "Quantity", "UnitPrice"}
    missing = required.difference(lines.columns)
    if missing:
        raise ValueError(f"Faltan columnas para calcular KPI: {sorted(missing)}")
    if lines.empty:
        raise ValueError("No es posible calcular KPI sobre un DataFrame vacío.")


def calculate_kpis(lines: pd.DataFrame) -> dict:
    """Calcula indicadores descriptivos sobre las líneas recibidas."""
    _validate_lines(lines)
    invoice_ids = lines["InvoiceNo"].astype("string").str.strip()
    return {
        "records": int(len(lines)),
        "invoices": int(invoice_ids.nunique()),
        "customers": int(lines["CustomerID"].nunique()),
        "recorded_revenue": float(pd.to_numeric(lines["Revenue"], errors="coerce").sum()),
        "quantity_sum": float(pd.to_numeric(lines["Quantity"], errors="coerce").sum()),
        "mean_unit_price": float(pd.to_numeric(lines["UnitPrice"], errors="coerce").mean()),
        "cancellation_lines": int(invoice_ids.str.startswith("C", na=False).sum()),
    }


def invoice_kpi_contributions(lines: pd.DataFrame) -> pd.DataFrame:
    """Resume contribuciones aditivas por factura; clientes no se suman como KPI."""
    _validate_lines(lines)
    work = lines.copy()
    work["InvoiceNo"] = work["InvoiceNo"].astype("string").str.strip()
    work["Revenue"] = pd.to_numeric(work["Revenue"], errors="coerce")
    work["Quantity"] = pd.to_numeric(work["Quantity"], errors="coerce")
    work["UnitPrice"] = pd.to_numeric(work["UnitPrice"], errors="coerce")
    work["is_cancellation_line"] = work["InvoiceNo"].str.startswith("C", na=False)
    result = work.groupby("InvoiceNo", dropna=False).agg(
        invoice_records=("InvoiceNo", "size"),
        invoice_recorded_revenue=("Revenue", "sum"),
        invoice_quantity_sum=("Quantity", "sum"),
        invoice_unit_price_sum=("UnitPrice", "sum"),
        invoice_unit_price_count=("UnitPrice", "count"),
        invoice_cancellation_lines=("is_cancellation_line", "sum"),
        invoice_customer_id=("CustomerID", "first"),
    ).reset_index()
    return result


def kpi_sensitivity(lines: pd.DataFrame, invoice_scores: pd.DataFrame,
                    flag_col: str = "if_anomaly", scenario_name: str | None = None) -> pd.DataFrame:
    """Compara KPI completos con un escenario hipotético sin facturas señaladas."""
    _validate_lines(lines)
    required = {"InvoiceNo", flag_col}
    missing = required.difference(invoice_scores.columns)
    if missing:
        raise ValueError(f"Faltan columnas en invoice_scores: {sorted(missing)}")
    if invoice_scores["InvoiceNo"].isna().any() or invoice_scores["InvoiceNo"].duplicated().any():
        raise ValueError("invoice_scores debe tener una fila única y no nula por factura.")

    full = calculate_kpis(lines)
    flagged_mask = pd.to_numeric(invoice_scores[flag_col], errors="coerce").eq(1)
    flagged = set(invoice_scores.loc[flagged_mask, "InvoiceNo"].astype("string").str.strip())
    invoice_ids = lines["InvoiceNo"].astype("string").str.strip()
    remaining = lines.loc[~invoice_ids.isin(flagged)]
    removed = lines.loc[invoice_ids.isin(flagged)]
    # Si el escenario retira todo, se conserva el cálculo con estructura vacía.
    if remaining.empty:
        scenario = {key: np.nan for key in full}
    else:
        scenario = calculate_kpis(remaining)
    removed_kpis = calculate_kpis(removed) if not removed.empty else {
        "records": 0, "invoices": 0, "customers": 0, "recorded_revenue": 0.0,
        "quantity_sum": 0.0, "mean_unit_price": np.nan, "cancellation_lines": 0,
    }

    rows = []
    for key, value in full.items():
        after = scenario[key]
        difference = value - after if pd.notna(after) else np.nan
        rows.append({
            "scenario": scenario_name or f"exclude_{flag_col}",
            "flag_column": flag_col,
            "flagged_invoices": int(len(flagged)),
            "records_in_flagged_invoices": int(removed_kpis["records"]),
            "kpi": key,
            "observed_all_records": value,
            "hypothetical_after_exclusion": after,
            "difference": difference,
            "difference_pct_of_observed": (
                difference / abs(value) * 100
                if pd.notna(difference) and value != 0 else np.nan
            ),
            "interpretation": "Escenario hipotético; no representa corrección ni eliminación de registros.",
        })
    return pd.DataFrame(rows)
