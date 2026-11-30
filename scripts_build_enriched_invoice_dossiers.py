"""Construye expedientes top 100 con evidencia de anomalía y relaciones."""
from pathlib import Path
import pandas as pd

from src.invoice_dossier_enrichment import enrich_dossiers_with_relations

ROOT = Path(__file__).resolve().parent
METRICS = Path(__import__("os").environ.get("BI_PYMES_ML_METRICS", ROOT / "results/metrics"))


def main():
    dossiers = pd.read_csv(METRICS / "invoice_review_dossiers_top100.csv")
    relations = pd.read_csv(METRICS / "invoice_relation_review_classified.csv")
    enriched = enrich_dossiers_with_relations(dossiers, relations)
    output = METRICS / "invoice_review_dossiers_enriched_top100.csv"
    enriched.to_csv(output, index=False)

    print(f"Expedientes: {len(enriched):,}")
    print("Con relaciones clasificadas:", int(enriched.classified_relation_count.gt(0).sum()))
    print("Con más de una contraparte propia:", int(enriched.has_multiple_counterparties.sum()))
    print("Reversos automáticos confirmados:", int(enriched.automatic_reversal_decision.sum()))
    print("\nPrimeros expedientes enriquecidos:")
    cols = ["InvoiceNo", "priority_rank", "priority_score", "flagged_by",
            "largest_deviation_feature", "classified_relation_count",
            "related_invoice_ids", "relation_categories",
            "max_amount_counterparty_degree", "has_multiple_counterparties",
            "review_status"]
    print(enriched.sort_values("priority_rank")[cols].head(20).to_string(index=False))
    print(f"\nArchivo: {output}")


if __name__ == "__main__":
    main()
