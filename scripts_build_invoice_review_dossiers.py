"""Construye expedientes experimentales de revisión para facturas prioritarias.

Integra puntuación, contexto de la factura, posibles pares por importe y
coincidencias exactas de líneas. No confirma errores ni modifica registros.
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent
METRICS = Path(__import__("os").environ.get("BI_PYMES_ML_METRICS", ROOT / "results/metrics"))
RAW = Path(__import__("os").environ.get("BI_PYMES_ML_DATA", ROOT / "data/raw/online_retail_II.xlsx"))
TOP_N = 100


def main():
    from src.preprocessing import load_retail_excel

    ranking_path = METRICS / "invoice_anomaly_priority_ranking.csv"
    evidence_path = METRICS / "invoice_review_evidence_top100.csv"
    amount_path = METRICS / "invoice_amount_link_evidence_audit.csv"
    exact_path = METRICS / "invoice_exact_reversal_candidates.csv"

    ranking = pd.read_csv(ranking_path)
    evidence = pd.read_csv(evidence_path)
    top = ranking.sort_values("priority_rank").head(TOP_N).copy()
    top_ids = set(top["InvoiceNo"].astype(str))

    amount = pd.read_csv(amount_path)
    exact = pd.read_csv(exact_path)

    amount["negative_id"] = amount["invoice_id_negative"].astype(str)
    amount["positive_id"] = amount["invoice_id_positive"].astype(str)
    exact["negative_id"] = exact["invoice_id_negative"].astype(str)
    exact["positive_id"] = exact["invoice_id_positive"].astype(str)

    amount_links = amount[
        amount["negative_id"].isin(top_ids) | amount["positive_id"].isin(top_ids)
    ].copy()
    exact_links = exact[
        exact["negative_id"].isin(top_ids) | exact["positive_id"].isin(top_ids)
    ].copy()

    # Un registro por factura del top: evidencia de anomalía más relaciones.
    context = evidence[evidence["InvoiceNo"].astype(str).isin(top_ids)].copy()
    dossier = context.copy()
    amount_summary = {}
    for invoice_id in top_ids:
        related = amount_links[
            (amount_links["negative_id"] == invoice_id)
            | (amount_links["positive_id"] == invoice_id)
        ]
        amount_summary[invoice_id] = {
            "amount_link_count": len(related),
            "amount_link_ids": " | ".join(
                (related["negative_id"] + " ↔ " + related["positive_id"]).tolist()
            ),
            "amount_link_evidence": " | ".join(
                related["evidence_tier"].fillna("").astype(str).tolist()
            ),
        }
    exact_summary = {}
    for invoice_id in top_ids:
        related = exact_links[
            (exact_links["negative_id"] == invoice_id)
            | (exact_links["positive_id"] == invoice_id)
        ]
        exact_summary[invoice_id] = {
            "exact_line_match_count": len(related),
            "exact_line_link_ids": " | ".join(
                (related["negative_id"] + " ↔ " + related["positive_id"]).tolist()
            ),
            "exact_line_evidence": " | ".join(
                related["pair_evidence"].fillna("").astype(str).tolist()
            ),
        }
    dossier["amount_link_count"] = dossier["InvoiceNo"].astype(str).map(
        lambda x: amount_summary[x]["amount_link_count"]
    )
    dossier["amount_link_ids"] = dossier["InvoiceNo"].astype(str).map(
        lambda x: amount_summary[x]["amount_link_ids"]
    )
    dossier["amount_link_evidence"] = dossier["InvoiceNo"].astype(str).map(
        lambda x: amount_summary[x]["amount_link_evidence"]
    )
    dossier["exact_line_match_count"] = dossier["InvoiceNo"].astype(str).map(
        lambda x: exact_summary[x]["exact_line_match_count"]
    )
    dossier["exact_line_link_ids"] = dossier["InvoiceNo"].astype(str).map(
        lambda x: exact_summary[x]["exact_line_link_ids"]
    )
    dossier["exact_line_evidence"] = dossier["InvoiceNo"].astype(str).map(
        lambda x: exact_summary[x]["exact_line_evidence"]
    )
    dossier["review_status"] = "Pendiente de revisión humana"
    dossier.to_csv(METRICS / "invoice_review_dossiers_top100.csv", index=False)

    # Lista de pares en formato largo para que cada relación se pueda revisar.
    pair_frames = []
    if not amount_links.empty:
        a = amount_links.copy()
        a["link_type"] = "Coincidencia de importe"
        a["evidence_level"] = a["evidence_tier"]
        a["review_detail"] = (
            "Importes opuestos; verificar cliente, fecha, productos y documento original."
        )
        pair_frames.append(a[[
            "link_type", "invoice_id_negative", "invoice_id_positive",
            "days_between", "total_revenue_negative", "total_revenue_positive",
            "amount_difference", "same_customer", "customer_missing_on_either_side",
            "same_description", "same_stock_codes", "quantity_opposite",
            "evidence_level", "review_detail"
        ]])
    if not exact_links.empty:
        e = exact_links.copy()
        e["link_type"] = "Coincidencia exacta de línea"
        e["evidence_level"] = e["review_priority"]
        e["review_detail"] = e["pair_evidence"]
        pair_frames.append(e[[
            "link_type", "invoice_id_negative", "invoice_id_positive",
            "days_between", "signed_revenue_negative", "signed_revenue_positive",
            "same_customer", "customer_missing_on_either_side",
            "same_description", "evidence_level", "review_detail"
        ]].rename(columns={
            "signed_revenue_negative": "total_revenue_negative",
            "signed_revenue_positive": "total_revenue_positive",
        }))
    if pair_frames:
        pd.concat(pair_frames, ignore_index=True, sort=False).to_csv(
            METRICS / "invoice_review_related_pairs_top100.csv", index=False
        )
    else:
        pd.DataFrame().to_csv(
            METRICS / "invoice_review_related_pairs_top100.csv", index=False
        )

    # Detalle transaccional completo para facturas del top y sus contrapartes.
    related_ids = set(top_ids)
    related_ids.update(amount_links["negative_id"].tolist())
    related_ids.update(amount_links["positive_id"].tolist())
    related_ids.update(exact_links["negative_id"].tolist())
    related_ids.update(exact_links["positive_id"].tolist())
    lines = load_retail_excel(str(RAW)).copy()
    lines["InvoiceNo"] = lines["InvoiceNo"].astype(str)
    detail = lines[lines["InvoiceNo"].isin(related_ids)].copy()
    detail["is_priority_invoice"] = detail["InvoiceNo"].isin(top_ids)
    detail.to_csv(METRICS / "invoice_review_transaction_lines_top100.csv", index=False)

    print(f"Facturas prioritarias incluidas: {len(top_ids):,}")
    print(f"Facturas con al menos un par por importe: {int(dossier.amount_link_count.gt(0).sum()):,}")
    print(f"Facturas con coincidencias exactas de línea: {int(dossier.exact_line_match_count.gt(0).sum()):,}")
    print(f"Pares por importe vinculados al top: {len(amount_links):,}")
    print(f"Coincidencias exactas de línea vinculadas al top: {len(exact_links):,}")
    print(f"Facturas únicas en detalle transaccional: {detail.InvoiceNo.nunique():,}")
    print(f"Líneas transaccionales exportadas: {len(detail):,}")
    print("\nPrimeros expedientes:")
    show = [
        "InvoiceNo", "priority_rank", "priority_score", "flagged_by",
        "largest_deviation_feature", "review_interpretation",
        "amount_link_count", "exact_line_match_count", "review_status",
    ]
    print(dossier[show].sort_values("priority_rank").head(15).to_string(index=False))
    print("\nArchivos:")
    for name in [
        "invoice_review_dossiers_top100.csv",
        "invoice_review_related_pairs_top100.csv",
        "invoice_review_transaction_lines_top100.csv",
    ]:
        print(METRICS / name)


if __name__ == "__main__":
    main()
