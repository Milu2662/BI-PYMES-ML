"""Construye una tabla de revisión de relaciones candidatas entre facturas."""
from pathlib import Path
import pandas as pd

from src.invoice_relation_assessment import build_relation_review_table

ROOT = Path(__file__).resolve().parent
METRICS = Path(__import__("os").environ.get("BI_PYMES_ML_METRICS", ROOT / "results/metrics"))


def main():
    similarity = pd.read_csv(METRICS / "invoice_link_product_similarity.csv")
    degree = pd.read_csv(METRICS / "invoice_link_multi_counterparty_audit.csv")
    review = build_relation_review_table(similarity, degree)
    output = METRICS / "invoice_relation_review_classified.csv"
    review.to_csv(output, index=False)

    print(f"Pares revisados: {len(review):,}")
    print("\nCategorías de revisión:")
    print(review["relation_review_category"].value_counts().to_string())
    print("\nRelaciones múltiples:", int(review["multiple_counterparty_flag"].sum()))
    print("Decisiones automáticas de reversión:", int(review["automatic_reversal_decision"].sum()))

    focus = review[
        review["invoice_id_negative"].isin(["A563186", "A563187", "C512770", "C556445"])
        | review["invoice_id_positive"].isin(["A563185", "512771", "556444"])
    ]
    print("\nCasos ilustrativos:")
    cols = ["invoice_id_negative", "invoice_id_positive", "stock_jaccard",
            "description_jaccard", "exact_line_groups", "degree_negative",
            "degree_positive", "relation_review_category"]
    print(focus[cols].to_string(index=False))
    print(f"\nArchivo: {output}")


if __name__ == "__main__":
    main()
