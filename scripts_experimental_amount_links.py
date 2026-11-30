"""Busca experimental de posibles reversos por importe total de factura.

Compara importes absolutos opuestos en facturas cercanas. No confirma vínculo,
error ni fraude; las coincidencias requieren revisión humana.
"""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
RAW = Path(__import__("os").environ.get("BI_PYMES_ML_DATA", ROOT / "data/raw/online_retail_II.xlsx"))
OUT = Path(__import__("os").environ.get("BI_PYMES_ML_METRICS", ROOT / "results/metrics"))
MAX_DAYS = 7
AMOUNT_TOLERANCE = 0.01


def _customer_key(value):
    if pd.isna(value):
        return ""
    try:
        return str(int(float(value)))
    except (TypeError, ValueError, OverflowError):
        return str(value).strip()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    from src.preprocessing import load_retail_excel

    lines = load_retail_excel(str(RAW)).copy()
    lines["invoice_id"] = lines["InvoiceNo"].astype(str)
    lines["customer_key"] = lines["CustomerID"].map(_customer_key)
    lines["is_credit"] = lines["invoice_id"].str.startswith("C")

    invoices = lines.groupby("invoice_id", as_index=False).agg(
        invoice_date=("InvoiceDate", "min"),
        customer_key=("customer_key", lambda s: next((v for v in s if v), "")),
        country=("Country", "first"),
        total_revenue=("Revenue", "sum"),
        line_count=("InvoiceNo", "size"),
        quantity_sum=("Quantity", "sum"),
        descriptions=("Description", lambda s: " | ".join(
            s.dropna().astype(str).drop_duplicates().head(5)
        )),
        stock_codes=("StockCode", lambda s: " | ".join(
            s.dropna().astype(str).drop_duplicates().head(8)
        )),
        is_credit=("is_credit", "first"),
    )
    invoices["amount_abs"] = invoices["total_revenue"].abs()
    invoices["amount_key"] = invoices["amount_abs"].round(2)

    negative = invoices[invoices["total_revenue"] < 0].copy()
    positive = invoices[invoices["total_revenue"] > 0].copy()
    pairs = negative.merge(
        positive, on="amount_key", suffixes=("_negative", "_positive"), how="inner"
    )
    pairs = pairs[
        pairs["invoice_id_negative"] != pairs["invoice_id_positive"]
    ].copy()

    pairs["amount_difference"] = (
        pairs["amount_abs_negative"] - pairs["amount_abs_positive"]
    ).abs()
    pairs = pairs[pairs["amount_difference"] <= AMOUNT_TOLERANCE].copy()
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
    pairs = pairs[~pairs["customer_conflict"]].copy()
    pairs["same_country"] = pairs["country_negative"].eq(pairs["country_positive"])
    pairs["review_priority"] = np.select(
        [
            pairs["same_customer"] & pairs["same_country"],
            pairs["same_customer"],
            pairs["same_country"] & pairs["customer_missing_on_either_side"],
        ],
        ["Alta", "Media-alta", "Media"],
        default="Exploratoria",
    )
    pairs["evidence"] = np.select(
        [
            pairs["same_customer"] & pairs["same_country"],
            pairs["same_customer"],
            pairs["customer_missing_on_either_side"],
        ],
        [
            "Importes opuestos; mismo cliente y país; revisar conceptos y líneas.",
            "Importes opuestos; mismo cliente; revisar conceptos y líneas.",
            "Importes opuestos; falta identificar cliente en al menos una factura.",
        ],
        default="Importes opuestos; evidencia contextual limitada.",
    )

    cols = [
        "invoice_id_negative", "invoice_id_positive",
        "invoice_date_negative", "invoice_date_positive", "days_between",
        "total_revenue_negative", "total_revenue_positive", "amount_difference",
        "customer_key_negative", "customer_key_positive", "same_customer",
        "customer_missing_on_either_side", "same_country",
        "line_count_negative", "line_count_positive",
        "quantity_sum_negative", "quantity_sum_positive",
        "descriptions_negative", "descriptions_positive",
        "stock_codes_negative", "stock_codes_positive",
        "review_priority", "evidence",
    ]
    pairs = pairs.sort_values(
        ["review_priority", "absolute_days_between", "amount_difference"],
        ascending=[True, True, True],
    )
    pairs[cols].to_csv(OUT / "invoice_amount_reversal_candidates.csv", index=False)

    print(f"Facturas agregadas: {len(invoices):,}")
    print(f"Facturas con importe negativo: {len(negative):,}")
    print(f"Facturas con importe positivo: {len(positive):,}")
    print(f"Pares por importe y ventana de {MAX_DAYS} días: {len(pairs):,}")
    print("\nPrioridad:")
    print(pairs["review_priority"].value_counts().to_string())
    print("\nPares de interés:")
    ids = {"C556445", "556444", "C512770", "512771"}
    print(pairs[
        pairs["invoice_id_negative"].isin(ids)
        | pairs["invoice_id_positive"].isin(ids)
    ][cols].to_string(index=False))
    print("\nPrimeros candidatos:")
    print(pairs[cols].head(25).to_string(index=False))
    print("\nArchivo:")
    print(OUT / "invoice_amount_reversal_candidates.csv")


if __name__ == "__main__":
    main()
