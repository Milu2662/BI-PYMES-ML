"""Genera clasificación explicable y la incorpora a los expedientes del top 100."""
from pathlib import Path
import pandas as pd

from src.invoice_link_evidence import classify_invoice_link_tables

ROOT = Path(__file__).resolve().parent
METRICS = Path(__import__("os").environ.get("BI_PYMES_ML_METRICS", ROOT / "results/metrics"))


def main():
    amount = pd.read_csv(METRICS / "invoice_amount_link_evidence_audit.csv")
    exact = pd.read_csv(METRICS / "invoice_exact_reversal_candidates.csv")
    classified = classify_invoice_link_tables(amount, exact)
    classified_path = METRICS / "invoice_link_evidence_classified.csv"
    classified.to_csv(classified_path, index=False)

    dossiers_path = METRICS / "invoice_review_dossiers_top100.csv"
    dossiers = pd.read_csv(dossiers_path, dtype={"InvoiceNo": str})
    related_path = METRICS / "invoice_review_related_pairs_top100.csv"
    related = pd.read_csv(related_path, dtype={
        "invoice_id_negative": str, "invoice_id_positive": str
    })
    keys = ["invoice_id_negative", "invoice_id_positive"]
    labels = classified[keys + [
        "evidence_category", "evidence_explanation", "confirmation_status",
        "exact_line_match", "amount_match", "same_customer",
        "customer_missing", "within_24h",
    ]]
    related = related.drop(columns=[
        "evidence_category", "evidence_explanation", "confirmation_status",
        "exact_line_match", "amount_match", "same_customer",
        "customer_missing", "within_24h",
    ], errors="ignore").merge(labels, on=keys, how="left", validate="many_to_one")
    related.to_csv(related_path, index=False)

    top_ids = set(dossiers["InvoiceNo"])
    selected = classified[
        classified["invoice_id_negative"].isin(top_ids)
        | classified["invoice_id_positive"].isin(top_ids)
    ]
    summary = {}
    for invoice_id in top_ids:
        rows = selected[
            selected["invoice_id_negative"].eq(invoice_id)
            | selected["invoice_id_positive"].eq(invoice_id)
        ]
        summary[invoice_id] = {
            "classified_link_count": len(rows),
            "link_evidence_categories": " | ".join(
                sorted(rows["evidence_category"].dropna().unique())
            ),
        }
    dossiers["classified_link_count"] = dossiers["InvoiceNo"].map(
        lambda value: summary[value]["classified_link_count"]
    )
    dossiers["link_evidence_categories"] = dossiers["InvoiceNo"].map(
        lambda value: summary[value]["link_evidence_categories"]
    )
    dossiers.to_csv(dossiers_path, index=False)

    print(f"Pares únicos clasificados: {len(classified):,}")
    print("\nCategorías:")
    print(classified["evidence_category"].value_counts().to_string())
    print("\nCasos del top 100:")
    print(selected[[
        *keys, "evidence_category", "days_between", "same_customer",
        "customer_missing", "exact_line_match", "amount_match",
    ]].to_string(index=False))
    print(f"\nActualizados: {classified_path}, {related_path}, {dossiers_path}")


if __name__ == "__main__":
    main()
