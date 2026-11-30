"""Ranking de facturas para revisión a partir de puntuaciones no supervisadas.

Las puntuaciones se convierten a percentiles dentro de cada detector para
hacerlas comparables sin asumir que comparten escala. El resultado prioriza
revisión; no confirma errores ni modifica los datos originales.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


DEFAULT_DETECTORS = {
    "Isolation Forest": ("if_score", "if_anomaly"),
    "LOF": ("lof_score", "lof_anomaly"),
    "MAD": ("baseline_score", "baseline_anomaly"),
}


def build_anomaly_prioritization(
    invoice_features: pd.DataFrame,
    detector_results: dict[str, pd.DataFrame],
    detector_columns: dict[str, tuple[str, str]] | None = None,
) -> pd.DataFrame:
    """Construye un ranking compuesto por percentiles de puntuación.

    Args:
        invoice_features: una fila por factura; debe contener InvoiceNo.
        detector_results: DataFrames puntuados por detector, cada uno con
            InvoiceNo, una columna de score y una etiqueta binaria.
        detector_columns: mapa opcional {detector: (score_col, flag_col)}.

    Returns:
        Una fila por factura con percentiles por detector, puntuación
        compuesta, rango, número de detectores que la señalaron y explicación.
    """
    if "InvoiceNo" not in invoice_features:
        raise ValueError("invoice_features debe contener InvoiceNo.")
    if invoice_features["InvoiceNo"].isna().any():
        raise ValueError("InvoiceNo no puede contener valores nulos.")
    if invoice_features["InvoiceNo"].duplicated().any():
        raise ValueError("invoice_features debe tener una fila por factura.")
    if not detector_results:
        raise ValueError("Debe proporcionarse al menos un detector.")

    config = detector_columns or DEFAULT_DETECTORS
    base = invoice_features[["InvoiceNo"]].copy()
    score_percentiles: list[str] = []
    flag_columns: list[str] = []

    for detector, result in detector_results.items():
        if detector not in config:
            raise ValueError(f"No hay configuración de columnas para {detector}.")
        score_col, flag_col = config[detector]
        required = {"InvoiceNo", score_col, flag_col}
        missing = required.difference(result.columns)
        if missing:
            raise ValueError(f"{detector}: faltan columnas {sorted(missing)}.")
        if result["InvoiceNo"].isna().any() or result["InvoiceNo"].duplicated().any():
            raise ValueError(f"{detector}: InvoiceNo debe ser único y no nulo.")

        part = result[["InvoiceNo", score_col, flag_col]].copy()
        part[score_col] = pd.to_numeric(part[score_col], errors="coerce")
        part[flag_col] = pd.to_numeric(part[flag_col], errors="coerce")
        part = part.rename(columns={
            score_col: f"{detector}_score",
            flag_col: f"{detector}_flag",
        })
        base = base.merge(part, on="InvoiceNo", how="left", validate="one_to_one")

        score_name = f"{detector}_score"
        pct_name = f"{detector}_percentile"
        flag_name = f"{detector}_flag"
        valid_scores = base[score_name].replace([np.inf, -np.inf], np.nan)
        base[pct_name] = valid_scores.rank(method="average", pct=True)
        base[flag_name] = pd.to_numeric(base[flag_name], errors="coerce")
        base[flag_name] = base[flag_name].where(base[flag_name].isin([0, 1]))
        score_percentiles.append(pct_name)
        flag_columns.append(flag_name)

    percentile_frame = base[score_percentiles]
    base["detectors_available"] = percentile_frame.notna().sum(axis=1)
    base["priority_score"] = percentile_frame.mean(axis=1, skipna=True)
    base["priority_percentile"] = base["priority_score"].rank(
        method="average", pct=True
    )
    base["priority_rank"] = base["priority_score"].rank(
        method="first", ascending=False
    ).astype("Int64")

    flag_frame = base[flag_columns]
    base["detectors_flagged"] = flag_frame.eq(1).sum(axis=1).astype(int)
    base["agreement_rate"] = (
        base["detectors_flagged"] / flag_frame.notna().sum(axis=1).replace(0, np.nan)
    )
    names = list(detector_results)
    base["flagged_by"] = [
        ", ".join(name for name, col in zip(names, flag_columns) if row[col] == 1)
        for _, row in flag_frame.iterrows()
    ]
    base["top_detector"] = percentile_frame.idxmax(axis=1).str.replace(
        "_percentile", "", regex=False
    )
    base["review_note"] = np.where(
        base["detectors_flagged"] > 0,
        "Señalada por uno o más métodos; requiere revisión humana.",
        "Prioridad relativa por puntuación; no señalada por etiquetas binarias.",
    )
    return base.sort_values(
        ["priority_score", "detectors_flagged"], ascending=[False, False]
    ).reset_index(drop=True)
