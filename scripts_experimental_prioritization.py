"""Experimento reproducible de ranking y explicación de alertas por factura.

No modifica datos de entrada ni incorpora esta lógica al producto final.
Ejecutar desde la raíz: .venv/bin/python scripts_experimental_prioritization.py
"""
from pathlib import Path
import itertools

import numpy as np
import pandas as pd

from src.preprocessing import load_retail_excel, build_invoice_features
from src.anomaly_detection import (
    FEATURES,
    fit_isolation_forest,
    fit_local_outlier_factor,
    statistical_baseline,
)
from src.prioritization import build_anomaly_prioritization


ROOT = Path(__file__).resolve().parent
METRICS = Path(__import__("os").environ.get("BI_PYMES_ML_METRICS", ROOT / "results/metrics"))
RAW = Path(__import__("os").environ.get("BI_PYMES_ML_DATA", ROOT / "data" / "raw" / "online_retail_II.xlsx"))
TOP_K = (0.01, 0.03, 0.05, 0.10)


def robust_feature_explanations(invoices: pd.DataFrame) -> pd.DataFrame:
    """Calcula contribución MAD por variable; no atribuye causas a IF/LOF."""
    cols = [c for c in FEATURES if c in invoices.columns]
    X = invoices[cols].replace([np.inf, -np.inf], np.nan)
    med = X.median()
    mad = (X - med).abs().median().replace(0, np.nan)
    rz = (0.6745 * (X - med).abs().div(mad)).replace([np.inf, -np.inf], np.nan)

    # La variable binaria cancellation_line_share tiene MAD=0 y no se
    # fuerza a una alerta: se documenta como no evaluable por esta fórmula.
    valid_cols = [c for c in cols if pd.notna(mad[c]) and mad[c] > 0]
    rz_valid = rz[valid_cols]
    result = invoices[["InvoiceNo"]].copy()
    result["mad_max_robust_z"] = rz_valid.max(axis=1, skipna=True)
    result["mad_top_feature"] = rz_valid.idxmax(axis=1).where(
        rz_valid.notna().any(axis=1), ""
    )
    result["mad_features_over_3_5"] = rz_valid.gt(3.5).sum(axis=1)
    result["mad_reason"] = result.apply(
        lambda row: (
            f"{row['mad_top_feature']}: desviación robusta "
            f"{row['mad_max_robust_z']:.2f}"
            if row["mad_top_feature"] else
            "Sin desviación MAD calculable en variables continuas."
        ),
        axis=1,
    )
    return result


def main() -> None:
    METRICS.mkdir(parents=True, exist_ok=True)
    print("Cargando dataset y agregando facturas...", flush=True)
    lines = load_retail_excel(str(RAW))
    invoices = build_invoice_features(lines)
    print(f"Facturas: {len(invoices):,}", flush=True)

    print("Ajustando detectores...", flush=True)
    _, if_result, _ = fit_isolation_forest(
        invoices, contamination=0.03, random_state=42
    )
    _, lof_result, _ = fit_local_outlier_factor(
        invoices, contamination=0.03, n_neighbors=20
    )
    mad_result, _ = statistical_baseline(invoices, threshold=3.5)

    detector_results = {
        "Isolation Forest": if_result,
        "LOF": lof_result,
        "MAD": mad_result,
    }
    ranking = build_anomaly_prioritization(invoices, detector_results)
    explanations = robust_feature_explanations(invoices)
    ranking = ranking.merge(
        explanations, on="InvoiceNo", how="left", validate="one_to_one"
    )

    ranking_path = METRICS / "invoice_anomaly_priority_ranking.csv"
    ranking.to_csv(ranking_path, index=False)
    print(f"Ranking guardado: {ranking_path}", flush=True)

    # Comparación de los primeros k% de cada ranking individual.
    score_cols = {
        "Isolation Forest": "if_score",
        "LOF": "lof_score",
        "MAD": "baseline_score",
    }
    top_sets = {}
    top_rows = []
    for detector, score_col in score_cols.items():
        ordered = if_result[["InvoiceNo", score_col]].copy() if detector == "Isolation Forest" else (
            lof_result[["InvoiceNo", score_col]].copy() if detector == "LOF"
            else mad_result[["InvoiceNo", score_col]].copy()
        )
        ordered = ordered.sort_values(score_col, ascending=False, kind="stable")
        for fraction in TOP_K:
            n = max(1, int(np.ceil(len(ordered) * fraction)))
            selected = set(ordered.head(n)["InvoiceNo"])
            top_sets[(detector, fraction)] = selected
            top_rows.append({
                "detector": detector,
                "top_fraction_pct": fraction * 100,
                "invoices_selected": n,
            })

    overlap_rows = []
    for fraction in TOP_K:
        for a, b in itertools.combinations(score_cols, 2):
            A, B = top_sets[(a, fraction)], top_sets[(b, fraction)]
            intersection = len(A & B)
            union = len(A | B)
            overlap_rows.append({
                "top_fraction_pct": fraction * 100,
                "detector_a": a,
                "detector_b": b,
                "top_a": len(A),
                "top_b": len(B),
                "intersection": intersection,
                "union": union,
                "jaccard_pct": 100 * intersection / union if union else 0,
            })
    pd.DataFrame(top_rows).to_csv(
        METRICS / "top_k_detector_counts.csv", index=False
    )
    pd.DataFrame(overlap_rows).to_csv(
        METRICS / "top_k_detector_overlap.csv", index=False
    )

    # Perfil descriptivo de la prioridad compuesta: cuántas facturas fueron
    # etiquetadas por 0, 1, 2 o 3 métodos y qué proporción ocupa el top 3%.
    agreement = (
        ranking["detectors_flagged"].value_counts().sort_index()
        .rename_axis("detectors_flagged").reset_index(name="invoice_count")
    )
    agreement["share_pct"] = 100 * agreement["invoice_count"] / len(ranking)
    agreement.to_csv(METRICS / "detector_flag_agreement_distribution.csv", index=False)

    print("\nResumen de detectores:", flush=True)
    for name, frame, flag in [
        ("Isolation Forest", if_result, "if_anomaly"),
        ("LOF", lof_result, "lof_anomaly"),
        ("MAD", mad_result, "baseline_anomaly"),
    ]:
        print(f"{name}: {int(frame[flag].sum()):,} alertas", flush=True)

    print("\nCoincidencia de top-k (Jaccard %):", flush=True)
    print(pd.DataFrame(overlap_rows).to_string(index=False), flush=True)
    print("\nDistribución de etiquetas:", flush=True)
    print(agreement.to_string(index=False), flush=True)
    print("\nTop 15 prioridades:", flush=True)
    cols = [
        "priority_rank", "InvoiceNo", "priority_score", "detectors_flagged",
        "flagged_by", "top_detector", "mad_reason",
    ]
    print(ranking[cols].head(15).to_string(index=False), flush=True)
    print("\nExperimento terminado. No se modificaron fuentes core ni datos originales.", flush=True)


if __name__ == "__main__":
    main()
