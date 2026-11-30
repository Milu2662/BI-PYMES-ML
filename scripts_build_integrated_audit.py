"""Consolida evidencia por factura y sensibilidad KPI en un flujo auditable.

No ajusta detectores, no modifica líneas fuente y no elimina transacciones.
La exclusión de facturas señaladas se calcula solo como escenario hipotético.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.preprocessing import load_retail_excel, build_invoice_features
from src.reliability import quality_dimensions
from src.kpi_calculation import calculate_kpis, invoice_kpi_contributions, kpi_sensitivity
from src.invoice_dossier_enrichment import enrich_dossiers_with_relations

ROOT = Path(__file__).resolve().parent
RAW = Path(__import__("os").environ.get("BI_PYMES_ML_DATA", ROOT / "data/raw/online_retail_II.xlsx"))
METRICS = Path(__import__("os").environ.get("BI_PYMES_ML_METRICS", ROOT / "results/metrics"))


def main() -> None:
    print("1/6 Cargando líneas fuente...", flush=True)
    lines = load_retail_excel(str(RAW))
    if lines["InvoiceNo"].isna().any():
        raise ValueError("Hay líneas sin InvoiceNo; revisar antes de consolidar.")
    lines["InvoiceNo"] = lines["InvoiceNo"].astype("string").str.strip()

    print("2/6 Calculando perfil de calidad y KPI observados...", flush=True)
    quality = quality_dimensions(lines)
    observed_kpis = calculate_kpis(lines)
    (METRICS / "integrated_data_quality_and_kpis.json").write_text(
        json.dumps({"quality": quality, "observed_kpis": observed_kpis},
                   ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print("3/6 Cargando ranking y relaciones clasificadas...", flush=True)
    ranking = pd.read_csv(METRICS / "invoice_anomaly_priority_ranking.csv")
    relations = pd.read_csv(METRICS / "invoice_relation_review_classified.csv")
    if ranking["InvoiceNo"].astype(str).duplicated().any():
        raise ValueError("El ranking contiene InvoiceNo duplicados.")
    if set(lines["InvoiceNo"].astype(str)) != set(ranking["InvoiceNo"].astype(str)):
        raise ValueError("Las facturas del ranking no coinciden con las líneas fuente.")

    print("4/6 Construyendo contribuciones y consolidado por factura...", flush=True)
    invoice_features = build_invoice_features(lines)
    contributions = invoice_kpi_contributions(lines)
    relation_summary = enrich_dossiers_with_relations(invoice_features, relations)
    integrated = relation_summary.merge(
        ranking, on="InvoiceNo", how="left", validate="one_to_one",
        suffixes=("", "_ranking")
    ).merge(contributions, on="InvoiceNo", how="left", validate="one_to_one")
    if len(integrated) != invoice_features["InvoiceNo"].nunique():
        raise AssertionError("El consolidado no conserva exactamente una fila por factura.")
    if integrated["InvoiceNo"].duplicated().any():
        raise AssertionError("El consolidado contiene facturas duplicadas.")
    integrated["automatic_reversal_decision"] = False
    integrated["source_records_changed"] = False
    integrated.to_csv(METRICS / "integrated_invoice_audit.csv", index=False)
    contributions.to_csv(METRICS / "invoice_kpi_contributions.csv", index=False)

    print("5/6 Calculando escenarios de sensibilidad KPI...", flush=True)
    scenarios = []
    detector_flags = {
        "Isolation Forest": "Isolation Forest_flag",
        "LOF": "LOF_flag",
        "MAD": "MAD_flag",
    }
    for name, flag_col in detector_flags.items():
        scenarios.append(kpi_sensitivity(lines, ranking, flag_col, name))

    top_n = max(1, int(np.ceil(len(ranking) * 0.03)))
    composite = ranking[["InvoiceNo", "priority_rank"]].copy()
    composite["priority_top_3pct"] = composite["priority_rank"].le(top_n).astype(int)
    scenarios.append(kpi_sensitivity(
        lines, composite, "priority_top_3pct", "Current_composite_ranking_top_3pct_exploratory"
    ))
    sensitivity = pd.concat(scenarios, ignore_index=True)
    sensitivity.to_csv(METRICS / "integrated_kpi_sensitivity.csv", index=False)

    print("6/6 Validando integridad y guardando resumen...", flush=True)
    summary = {
        "source_rows": int(len(lines)),
        "source_invoices": int(lines["InvoiceNo"].nunique()),
        "ranking_invoices": int(ranking["InvoiceNo"].nunique()),
        "integrated_invoice_rows": int(len(integrated)),
        "classified_relation_pairs": int(len(relations)),
        "invoices_with_relations": int(integrated["classified_relation_count"].gt(0).sum()),
        "automatic_reversal_decisions": 0,
        "source_records_changed": False,
        "priority_top_3pct_invoice_count": int(top_n),
        "observed_kpis": observed_kpis,
        "quality_index": quality["observed_quality_index"],
        "sensitivity_scenarios": list(detector_flags) + ["Current composite ranking top 3% (exploratory)"],
    }
    (METRICS / "integrated_audit_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print("\nArchivos generados:")
    for name in [
        "integrated_data_quality_and_kpis.json",
        "invoice_kpi_contributions.csv",
        "integrated_invoice_audit.csv",
        "integrated_kpi_sensitivity.csv",
        "integrated_audit_summary.json",
    ]:
        print(METRICS / name)


if __name__ == "__main__":
    main()
