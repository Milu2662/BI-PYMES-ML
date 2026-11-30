"""Experimento de vínculos entre facturas mediante líneas exactamente opuestas.

Se limita a coincidencias temporales cercanas y clientes compatibles para reducir
falsos positivos. Los resultados son candidatos, no relaciones confirmadas.
"""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
RAW = Path(__import__("os").environ.get("BI_PYMES_ML_DATA", ROOT / "data/raw/online_retail_II.xlsx"))
OUT = Path(__import__("os").environ.get("BI_PYMES_ML_METRICS", ROOT / "results/metrics"))
MAX_DAYS = 1


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    from src.preprocessing import load_retail_excel
    lines = load_retail_excel(str(RAW)).copy()
    lines["invoice_id"] = lines["InvoiceNo"].astype(str)
    lines["quantity_sign"] = np.sign(lines["Quantity"])
    lines["abs_quantity"] = lines["Quantity"].abs()
    lines["unit_price_key"] = lines["UnitPrice"].round(2)
    lines["customer_key"] = (
        lines["CustomerID"].astype("Int64").astype(str).replace("<NA>", "")
    )

    keys = [
        "invoice_id", "StockCode", "unit_price_key", "abs_quantity",
        "quantity_sign", "customer_key",
    ]
    grouped = lines.groupby(keys, dropna=False).agg(
        line_count=("InvoiceNo", "size"),
        invoice_date=("InvoiceDate", "min"),
        description=("Description", "first"),
        country=("Country", "first"),
        signed_revenue=("Revenue", "sum"),
    ).reset_index()

    positive = grouped[grouped["quantity_sign"] > 0].copy()
    negative = grouped[grouped["quantity_sign"] < 0].copy()
    join_keys = ["StockCode", "unit_price_key", "abs_quantity"]
    pairs = negative.merge(
        positive, on=join_keys, suffixes=("_negative", "_positive"), how="inner"
    )
    pairs = pairs[pairs["invoice_id_negative"] != pairs["invoice_id_positive"]].copy()
    pairs["days_between"] = (
        pairs["invoice_date_positive"] - pairs["invoice_date_negative"]
    ).dt.total_seconds() / 86400
    pairs["absolute_days_between"] = pairs["days_between"].abs()
    pairs = pairs[pairs["absolute_days_between"] <= MAX_DAYS].copy()

    pairs["same_customer"] = (
        pairs["customer_key_negative"].ne("")
        & pairs["customer_key_negative"].eq(pairs["customer_key_positive"])
    )
    pairs["customer_missing_on_either_side"] = (
        pairs["customer_key_negative"].eq("")
        | pairs["customer_key_positive"].eq("")
    )
    pairs["customer_conflict"] = (
        pairs["customer_key_negative"].ne("")
        & pairs["customer_key_positive"].ne("")
        & ~pairs["same_customer"]
    )
    # Si ambos clientes están informados y son distintos, no se propone vínculo.
    pairs = pairs[~pairs["customer_conflict"]].copy()
    pairs["same_description"] = (
        pairs["description_negative"].fillna("").eq(
            pairs["description_positive"].fillna("")
        )
    )
    pairs["same_country"] = pairs["country_negative"].eq(pairs["country_positive"])
    pairs["review_priority"] = np.select(
        [
            pairs["same_customer"] & pairs["same_description"],
            pairs["same_customer"],
            pairs["same_description"],
        ],
        ["Alta", "Media-alta", "Media"],
        default="Exploratoria",
    )
    pairs["pair_evidence"] = np.select(
        [
            pairs["same_customer"] & pairs["same_description"],
            pairs["same_customer"],
            pairs["same_description"],
        ],
        [
            "Mismo producto, precio y cantidad opuesta; mismo cliente y descripción.",
            "Mismo producto, precio y cantidad opuesta; mismo cliente.",
            "Mismo producto, precio y cantidad opuesta; descripción igual, cliente ausente.",
        ],
        default="Coincidencia exacta de producto, precio y cantidad; cliente no confirmado.",
    )

    cols = [
        "invoice_id_negative", "invoice_id_positive",
        "invoice_date_negative", "invoice_date_positive", "days_between",
        "StockCode", "description_negative", "unit_price_key", "abs_quantity",
        "signed_revenue_negative", "signed_revenue_positive",
        "customer_key_negative", "customer_key_positive", "same_customer",
        "customer_missing_on_either_side", "same_country", "same_description",
        "review_priority", "pair_evidence",
    ]
    pairs = pairs.sort_values(
        ["review_priority", "absolute_days_between"],
        ascending=[True, True],
    )
    pairs[cols].to_csv(OUT / "invoice_exact_reversal_candidates.csv", index=False)

    # Vista compacta por par de facturas, evitando una fila por cada producto.
    pair_summary = pairs.groupby(
        ["invoice_id_negative", "invoice_id_positive"], as_index=False
    ).agg(
        matched_products=("StockCode", "nunique"),
        matched_line_groups=("StockCode", "size"),
        matched_abs_quantity=("abs_quantity", "sum"),
        days_between=("days_between", "first"),
        same_customer=("same_customer", "max"),
        customer_missing=("customer_missing_on_either_side", "max"),
        same_description=("same_description", "max"),
        review_priority=("review_priority", lambda s: (
            "Alta" if "Alta" in set(s) else
            "Media-alta" if "Media-alta" in set(s) else
            "Media" if "Media" in set(s) else "Exploratoria"
        )),
    )
    pair_summary = pair_summary.sort_values(
        ["review_priority", "matched_products"],
        ascending=[True, False],
    )
    pair_summary.to_csv(OUT / "invoice_reversal_candidate_pairs.csv", index=False)

    print(f"Facturas con líneas: {grouped.invoice_id.nunique():,}")
    print(f"Coincidencias de líneas dentro de {MAX_DAYS} día(s): {len(pairs):,}")
    print(f"Pares únicos de facturas: {len(pair_summary):,}")
    print("Prioridad por líneas:")
    print(pairs["review_priority"].value_counts().to_string())
    print("\nPares con más productos coincidentes:")
    print(pair_summary.head(30).to_string(index=False))
    print("\nArchivos:")
    print(OUT / "invoice_exact_reversal_candidates.csv")
    print(OUT / "invoice_reversal_candidate_pairs.csv")


if __name__ == "__main__":
    main()
