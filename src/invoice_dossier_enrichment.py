"""Enriquece expedientes de revisión con relaciones candidatas clasificadas."""
from __future__ import annotations

import pandas as pd


def enrich_dossiers_with_relations(dossiers: pd.DataFrame,
                                   relations: pd.DataFrame) -> pd.DataFrame:
    """Agrega un resumen por factura sin perder ni duplicar expedientes."""
    if "InvoiceNo" not in dossiers:
        raise ValueError("dossiers debe contener InvoiceNo.")
    required = {
        "invoice_id_negative", "invoice_id_positive", "relation_review_category",
        "relation_review_rationale", "stock_jaccard", "description_jaccard",
        "degree_negative", "degree_positive", "multiple_counterparty_flag",
        "automatic_reversal_decision",
    }
    missing = required.difference(relations.columns)
    if missing:
        raise ValueError(f"relations no contiene columnas: {sorted(missing)}")
    if dossiers["InvoiceNo"].isna().any() or dossiers["InvoiceNo"].duplicated().any():
        raise ValueError("dossiers debe tener una fila por InvoiceNo no nulo.")

    relation_rows = []
    for _, row in relations.iterrows():
        negative = str(row["invoice_id_negative"])
        positive = str(row["invoice_id_positive"])
        degree_negative = int(row["degree_negative"])
        degree_positive = int(row["degree_positive"])
        for invoice_id, counterpart, own_degree in (
            (negative, positive, degree_negative),
            (positive, negative, degree_positive),
        ):
            relation_rows.append({
                "InvoiceNo": invoice_id,
                "counterpart_invoice": counterpart,
                "relation_review_category": row["relation_review_category"],
                "relation_review_rationale": row["relation_review_rationale"],
                "stock_jaccard": row["stock_jaccard"],
                "description_jaccard": row["description_jaccard"],
                "counterparty_degree": own_degree,
                "multiple_counterparty_flag": own_degree > 1,
                "automatic_reversal_decision": bool(row["automatic_reversal_decision"]),
            })
    expanded = pd.DataFrame(relation_rows)
    summaries = []
    for invoice_id, group in expanded.groupby("InvoiceNo", sort=False):
        categories = group["relation_review_category"].value_counts()
        summaries.append({
            "InvoiceNo": invoice_id,
            "classified_relation_count": int(len(group)),
            "related_invoice_ids": " | ".join(sorted(group["counterpart_invoice"].unique())),
            "relation_categories": " | ".join(
                f"{category}: {int(count)}" for category, count in categories.items()
            ),
            "max_stock_jaccard_with_counterparty": group["stock_jaccard"].max(),
            "max_description_jaccard_with_counterparty": group["description_jaccard"].max(),
            "max_amount_counterparty_degree": int(group["counterparty_degree"].max()),
            "has_multiple_counterparties": bool(group["multiple_counterparty_flag"].any()),
            "automatic_reversal_count": int(group["automatic_reversal_decision"].sum()),
            "relation_review_required": True,
        })
    summary = pd.DataFrame(summaries)
    result = dossiers.copy()
    result["InvoiceNo"] = result["InvoiceNo"].astype(str)
    summary["InvoiceNo"] = summary["InvoiceNo"].astype(str)
    result = result.merge(summary, on="InvoiceNo", how="left", validate="one_to_one")
    result["classified_relation_count"] = result["classified_relation_count"].fillna(0).astype(int)
    result["related_invoice_ids"] = result["related_invoice_ids"].fillna("")
    result["relation_categories"] = result["relation_categories"].fillna("")
    result["max_amount_counterparty_degree"] = result[
        "max_amount_counterparty_degree"
    ].fillna(0).astype(int)
    result["has_multiple_counterparties"] = result[
        "has_multiple_counterparties"
    ].fillna(False).astype(bool)
    result["automatic_reversal_count"] = result["automatic_reversal_count"].fillna(0).astype(int)
    result["relation_review_required"] = result["relation_review_required"].fillna(False).astype(bool)
    result["automatic_reversal_decision"] = False
    return result
