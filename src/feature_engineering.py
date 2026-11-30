"""Variables por factura: modelo base y modelo enriquecido con códigos especiales.

Reúne en un módulo la lógica que estaba en los notebooks 03 y 04 para que el
tablero y los scripts usen exactamente las mismas definiciones.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .anomaly_detection import FEATURES as BASE_FEATURES

# Códigos de producto especiales identificados en el notebook 04.
SPECIAL_CATEGORIES = {
    "POST": "POSTAGE",
    "DOT": "POSTAGE",
    "M": "MANUAL_ADJUSTMENT",
    "C2": "CARRIAGE",
    "D": "DISCOUNT",
    "S": "SAMPLES",
    "BANK CHARGES": "BANK_CHARGE",
    "ADJUST": "ACCOUNTING_ADJUSTMENT",
    "ADJUST2": "ACCOUNTING_ADJUSTMENT",
    "AMAZONFEE": "PLATFORM_FEE",
    "CRUK": "COMMISSION",
    "B": "BAD_DEBT_ADJUSTMENT",
}

# Isolation Forest enriquecido (notebook 04): 16 variables.
IF_ENRICHED_FEATURES = BASE_FEATURES + [
    "special_line_share",
    "share_STANDARD_PRODUCT",
    "share_POSTAGE",
    "share_MANUAL_ADJUSTMENT",
    "share_DISCOUNT",
    "share_BANK_CHARGE",
    "share_PLATFORM_FEE",
]

# LOF y z modificado sobre el conjunto completo (notebook 05): 14 variables.
ENRICHED_14_FEATURES = [
    "line_count", "total_quantity", "mean_quantity", "mean_unit_price",
    "total_revenue", "revenue_abs", "min_unit_price", "max_unit_price",
    "special_line_share", "share_POSTAGE", "share_MANUAL_ADJUSTMENT",
    "share_DISCOUNT", "share_BANK_CHARGE", "share_PLATFORM_FEE",
]

INVOICE_TYPE_LABELS = {
    "STANDARD_ONLY": "Solo productos",
    "MIXED": "Mixta",
    "SPECIAL_ONLY": "Solo códigos especiales",
}


def invoice_composition(lines: pd.DataFrame) -> pd.DataFrame:
    """Clasifica las líneas por tipo de código y resume cada factura."""
    if not {"InvoiceNo", "StockCode"}.issubset(lines.columns):
        raise ValueError("Se necesitan las columnas InvoiceNo y StockCode.")
    work = pd.DataFrame({
        "InvoiceNo": lines["InvoiceNo"].astype("string").str.strip(),
        "StockCode_norm": lines["StockCode"].astype("string").str.strip().str.upper(),
    })
    work["transaction_category"] = (
        work["StockCode_norm"].map(SPECIAL_CATEGORIES).fillna("STANDARD_PRODUCT")
    )
    comp = pd.crosstab(work["InvoiceNo"], work["transaction_category"])
    if "STANDARD_PRODUCT" not in comp.columns:
        comp["STANDARD_PRODUCT"] = 0
    comp["total_lines"] = comp.sum(axis=1)
    comp["special_line_share"] = 1 - comp["STANDARD_PRODUCT"] / comp["total_lines"]
    special_cols = [c for c in comp.columns
                    if c not in ("STANDARD_PRODUCT", "total_lines", "special_line_share")]
    has_standard = comp["STANDARD_PRODUCT"] > 0
    has_special = comp[special_cols].sum(axis=1) > 0
    comp["invoice_type"] = np.select(
        [has_standard & has_special, ~has_standard & has_special],
        ["MIXED", "SPECIAL_ONLY"], default="STANDARD_ONLY")
    category_cols = [c for c in comp.columns
                     if c not in ("total_lines", "special_line_share", "invoice_type")]
    for col in category_cols:
        comp[f"share_{col}"] = comp[col] / comp["total_lines"]
    # Columnas que el modelo espera aunque el archivo no tenga esos códigos.
    for col in IF_ENRICHED_FEATURES:
        if col.startswith("share_") and col not in comp.columns:
            comp[col] = 0.0
    keep = ["special_line_share", "invoice_type"] + [c for c in comp.columns if c.startswith("share_")]
    return comp[keep].reset_index()


def build_enriched_features(invoice: pd.DataFrame, lines: pd.DataFrame) -> pd.DataFrame:
    """Une las variables base con la composición de la factura."""
    comp = invoice_composition(lines)
    out = invoice.copy()
    out["InvoiceNo"] = out["InvoiceNo"].astype("string").str.strip()
    out = out.merge(comp, on="InvoiceNo", how="left", validate="one_to_one")
    out["invoice_type_es"] = out["invoice_type"].map(INVOICE_TYPE_LABELS)
    out["is_cancellation_invoice"] = out["InvoiceNo"].str.startswith("C", na=False)
    return out
