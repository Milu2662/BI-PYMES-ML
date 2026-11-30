"""Audita y corrige los conteos de relaciones en expedientes prioritarios.

Distingue grupos de líneas coincidentes, pares únicos de facturas y contrapartes
únicas. Evita presentar varias líneas del mismo par como varios vínculos.
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent
METRICS = Path(__import__("os").environ.get("BI_PYMES_ML_METRICS", ROOT / "results/metrics"))


def main():
    dossier_path = METRICS / "invoice_review_dossiers_top100.csv"
    dossier = pd.read_csv(dossier_path, dtype={"InvoiceNo": str})
    top_ids = set(dossier["InvoiceNo"])

    amount = pd.read_csv(
        METRICS / "invoice_amount_link_evidence_audit.csv",
        dtype={"invoice_id_negative": str, "invoice_id_positive": str},
    )
    exact = pd.read_csv(
        METRICS / "invoice_exact_reversal_candidates.csv",
        dtype={"invoice_id_negative": str, "invoice_id_positive": str},
    )

    # Deduplicar pares de facturas para contar vínculos, sin perder el detalle
    # de productos que coincide en el archivo original de líneas exactas.
    exact_pairs = exact.drop_duplicates(
        ["invoice_id_negative", "invoice_id_positive"]
    ).copy()
    amount_pairs = amount.drop_duplicates(
        ["invoice_id_negative", "invoice_id_positive"]
    ).copy()

    rows = []
    for invoice_id in sorted(top_ids):
        a = amount_pairs[
            amount_pairs["invoice_id_negative"].eq(invoice_id)
            | amount_pairs["invoice_id_positive"].eq(invoice_id)
        ]
        e = exact_pairs[
            exact_pairs["invoice_id_negative"].eq(invoice_id)
            | exact_pairs["invoice_id_positive"].eq(invoice_id)
        ]
        counterparties = set(a["invoice_id_negative"]) | set(a["invoice_id_positive"])
        counterparties.discard(invoice_id)
        exact_counterparties = set(e["invoice_id_negative"]) | set(e["invoice_id_positive"])
        exact_counterparties.discard(invoice_id)
        rows.append({
            "InvoiceNo": invoice_id,
            "unique_amount_pairs": len(a),
            "unique_amount_counterparties": len(counterparties),
            "unique_exact_line_pairs": len(e),
            "unique_exact_line_counterparties": len(exact_counterparties),
            "exact_line_groups_for_pairs": int(
                exact[
                    exact["invoice_id_negative"].eq(invoice_id)
                    | exact["invoice_id_positive"].eq(invoice_id)
                ].shape[0]
            ),
            "amount_pair_ids": " | ".join(
                (a["invoice_id_negative"] + " ↔ " + a["invoice_id_positive"]).tolist()
            ),
            "exact_pair_ids": " | ".join(
                (e["invoice_id_negative"] + " ↔ " + e["invoice_id_positive"]).tolist()
            ),
        })

    counts = pd.DataFrame(rows)
    corrected = dossier.drop(columns=[
        "amount_link_count", "exact_line_match_count",
        "amount_link_ids", "exact_line_link_ids",
    ], errors="ignore").merge(counts, on="InvoiceNo", how="left", validate="one_to_one")
    corrected.to_csv(METRICS / "invoice_review_dossiers_top100.csv", index=False)
    counts.to_csv(METRICS / "invoice_review_dossier_link_counts.csv", index=False)

    # Pares únicos vinculados al conjunto prioritario.
    amount_top = amount_pairs[
        amount_pairs["invoice_id_negative"].isin(top_ids)
        | amount_pairs["invoice_id_positive"].isin(top_ids)
    ]
    exact_top = exact_pairs[
        exact_pairs["invoice_id_negative"].isin(top_ids)
        | exact_pairs["invoice_id_positive"].isin(top_ids)
    ]

    print(f"Facturas prioritarias: {len(top_ids):,}")
    print(f"Pares únicos por importe vinculados al top: {len(amount_top):,}")
    print(f"Pares únicos por líneas exactas vinculados al top: {len(exact_top):,}")
    print(f"Grupos de líneas coincidentes de esos pares: {int(exact[(exact.invoice_id_negative.isin(top_ids)) | (exact.invoice_id_positive.isin(top_ids))].shape[0]):,}")
    print(f"Facturas con contrapartes por importe: {int(counts.unique_amount_counterparties.gt(0).sum()):,}")
    print(f"Facturas con contrapartes por líneas exactas: {int(counts.unique_exact_line_counterparties.gt(0).sum()):,}")
    print("\nDetalle por factura:")
    print(counts[counts.unique_amount_pairs.gt(0) | counts.unique_exact_line_pairs.gt(0)].to_string(index=False))
    print("\nActualizados:")
    print(METRICS / "invoice_review_dossiers_top100.csv")
    print(METRICS / "invoice_review_dossier_link_counts.csv")


if __name__ == "__main__":
    main()
