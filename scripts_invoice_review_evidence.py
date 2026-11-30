"""Genera evidencia interpretable de las facturas priorizadas.

El archivo resultante es una ayuda para revisión humana, no un dictamen de error.
"""
from pathlib import Path
import numpy as np
import pandas as pd

from src.preprocessing import load_retail_excel, build_invoice_features
from src.anomaly_detection import FEATURES

ROOT = Path(__file__).resolve().parent
RAW = Path(__import__("os").environ.get("BI_PYMES_ML_DATA", ROOT / "data/raw/online_retail_II.xlsx"))
RANKING = Path(__import__("os").environ.get("BI_PYMES_ML_METRICS", ROOT / "results/metrics")) / "invoice_anomaly_priority_ranking.csv"
OUT = Path(__import__("os").environ.get("BI_PYMES_ML_METRICS", ROOT / "results/metrics")) / "invoice_review_evidence_top100.csv"


def main():
    lines = load_retail_excel(str(RAW))
    invoices = build_invoice_features(lines)
    ranking = pd.read_csv(RANKING).sort_values("priority_rank").head(100).copy()

    X = invoices[[c for c in FEATURES if c in invoices]].replace(
        [np.inf, -np.inf], np.nan
    )
    med = X.median()
    mad = (X - med).abs().median().replace(0, np.nan)
    rz = (0.6745 * (X - med).abs().div(mad)).replace([np.inf, -np.inf], np.nan)
    valid = [c for c in rz if pd.notna(mad[c]) and mad[c] > 0]
    rz = rz[valid]

    explain = invoices[["InvoiceNo"]].copy()
    explain["largest_deviation_feature"] = rz.idxmax(axis=1)
    explain["largest_robust_z"] = rz.max(axis=1)
    explain["top_3_deviation_features"] = rz.apply(
        lambda row: "; ".join(
            f"{c}={row[c]:.2f}" for c in row.nlargest(3).index if pd.notna(row[c])
        ), axis=1
    )
    explain["features_over_3_5"] = rz.gt(3.5).sum(axis=1)

    grouped = lines.groupby("InvoiceNo", dropna=False).agg(
        source_line_count=("InvoiceNo", "size"),
        source_quantity_sum=("Quantity", "sum"),
        source_revenue_sum=("Revenue", "sum"),
        source_min_unit_price=("UnitPrice", "min"),
        source_max_unit_price=("UnitPrice", "max"),
        source_distinct_stockcodes=("StockCode", "nunique"),
        source_distinct_descriptions=("Description", "nunique"),
        source_first_date=("InvoiceDate", "min"),
        source_last_date=("InvoiceDate", "max"),
        source_customer_id=("CustomerID", "first"),
        source_country=("Country", "first"),
        source_descriptions=("Description", lambda s: " | ".join(
            s.dropna().astype(str).drop_duplicates().head(5)
        )),
        source_stockcodes=("StockCode", lambda s: " | ".join(
            s.dropna().astype(str).drop_duplicates().head(5)
        )),
    ).reset_index()

    result = ranking.merge(explain, on="InvoiceNo", how="left", validate="one_to_one")
    result = result.merge(grouped, on="InvoiceNo", how="left", validate="one_to_one")
    result["invoice_has_C_prefix"] = result["InvoiceNo"].astype(str).str.startswith("C")
    result["negative_quantity"] = result["source_quantity_sum"] < 0
    result["single_line_invoice"] = result["source_line_count"].eq(1)
    result["review_interpretation"] = np.select(
        [
            result["invoice_has_C_prefix"] & result["negative_quantity"],
            result["source_quantity_sum"].gt(10000),
            result["largest_deviation_feature"].eq("min_unit_price"),
        ],
        [
            "Prefijo C y cantidad negativa: compatible con cancelación/devolución; verificar relación con factura original.",
            "Cantidad agregada muy elevada: revisar volumen, producto y posible relación con otra factura.",
            "Precio mínimo extremo: revisar concepto, código y naturaleza del cargo; no asumir error.",
        ],
        default="Revisar líneas fuente, contexto comercial y variables que explican la puntuación.",
    )
    result.to_csv(OUT, index=False)
    print(f"Archivo generado: {OUT}")
    print(f"Casos exportados: {len(result)}")
    print("\nResumen interpretativo:")
    print(result["review_interpretation"].value_counts().to_string())
    print("\nMuestra:")
    cols = [
        "priority_rank", "InvoiceNo", "priority_score", "flagged_by",
        "source_line_count", "source_quantity_sum", "source_revenue_sum",
        "source_descriptions", "top_3_deviation_features", "review_interpretation",
    ]
    print(result[cols].head(20).to_string(index=False))


if __name__ == "__main__":
    main()
