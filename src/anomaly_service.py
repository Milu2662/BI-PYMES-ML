"""Ejecuciones interactivas de los detectores, separadas de los resultados oficiales."""
from __future__ import annotations

import warnings
from datetime import datetime

import pandas as pd

from .anomaly_detection import FEATURES as BASE_FEATURES, fit_isolation_forest, fit_local_outlier_factor, statistical_baseline
from .feature_engineering import IF_ENRICHED_FEATURES, ENRICHED_14_FEATURES

warnings.filterwarnings("ignore", message="Duplicate values are leading")

FEATURE_SETS = {
    "Base (9 variables)": BASE_FEATURES,
    "Enriquecido (14 variables)": ENRICHED_14_FEATURES,
    "Enriquecido IF (16 variables)": IF_ENRICHED_FEATURES,
}

FEATURE_LABELS = {
    "line_count": "Líneas", "total_quantity": "Cantidad total", "mean_quantity": "Cantidad media",
    "mean_unit_price": "Precio unitario medio", "total_revenue": "Ingreso total", "revenue_abs": "Ingreso absoluto",
    "min_unit_price": "Precio mínimo", "max_unit_price": "Precio máximo",
    "cancellation_line_share": "Proporción de cancelación", "special_line_share": "Proporción de códigos especiales",
}


def run_detector(invoices: pd.DataFrame, method: str, features: list[str], contamination: float = 0.03,
                 n_neighbors: int = 20, threshold: float = 3.5, n_estimators: int = 300,
                 random_state: int = 42) -> dict:
    """Ejecuta un detector y devuelve marcas, puntajes y la configuración usada."""
    cols = [c for c in features if c in invoices.columns]
    if method == "Isolation Forest":
        pipe, out, used = fit_isolation_forest(invoices, contamination, random_state, feature_cols=cols)
        if n_estimators != 300:
            pipe.set_params(model__n_estimators=n_estimators)
            pipe.fit(invoices[used])
            out["if_anomaly"] = (pipe.predict(invoices[used]) == -1).astype(int)
            out["if_score"] = -pipe.decision_function(invoices[used])
        flag, score = out["if_anomaly"], out["if_score"]
    elif method == "LOF":
        _, out, used = fit_local_outlier_factor(invoices, contamination, n_neighbors, feature_cols=cols)
        flag, score = out["lof_anomaly"], out["lof_score"]
    elif method == "Z modificado":
        out, used = statistical_baseline(invoices, feature_cols=cols, threshold=threshold)
        flag, score = out["baseline_anomaly"], out["baseline_score"]
    else:
        raise ValueError(f"Método desconocido: {method}")
    res = pd.DataFrame({"InvoiceNo": invoices["InvoiceNo"].to_numpy(), "flag": flag.to_numpy().astype(int),
                        "score": score.to_numpy()})
    return {
        "method": method, "features": used, "contamination": contamination, "n_neighbors": n_neighbors,
        "threshold": threshold, "n_estimators": n_estimators, "random_state": random_state,
        "result": res, "created": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
