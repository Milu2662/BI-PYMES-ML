"""Reproduce las cifras del artículo con los mismos datos y parámetros.

Uso:
    python scripts_reproduce_article_results.py [--input data/raw/online_retail_II.xlsx]

Genera data/processed/ (líneas y variables por factura) y
results/reproduction/ (detecciones, métricas sintéticas, sensibilidad de KPI y
una comparación contra las cifras oficiales). No modifica el Excel ni
results/official/.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import warnings
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from src.preprocessing import load_retail_excel, build_invoice_features, quality_profile  # noqa: E402
from src.reliability import quality_dimensions  # noqa: E402
from src.feature_engineering import (  # noqa: E402
    build_enriched_features, IF_ENRICHED_FEATURES, ENRICHED_14_FEATURES)
from src.anomaly_detection import (  # noqa: E402
    fit_isolation_forest, fit_local_outlier_factor, statistical_baseline)
from src.experimental import run_comparison  # noqa: E402
from src.kpi_calculation import kpi_sensitivity  # noqa: E402
from src import official_results as off  # noqa: E402

warnings.filterwarnings("ignore", message="Duplicate values are leading")


def load_or_cache(xlsx: Path, processed: Path) -> pd.DataFrame:
    cache = processed / "retail_lines.pkl"
    if cache.exists() and cache.stat().st_mtime > xlsx.stat().st_mtime:
        return pd.read_pickle(cache)
    df = load_retail_excel(xlsx)
    df.to_pickle(cache)
    return df


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default=str(ROOT / "data/raw/online_retail_II.xlsx"))
    args = ap.parse_args()
    xlsx = Path(args.input)
    if not xlsx.exists():
        print(f"No existe el archivo {xlsx}. Descárgalo de la UCI (doi 10.24432/C5CG6D).")
        return 1
    processed = ROOT / "data/processed"; processed.mkdir(parents=True, exist_ok=True)
    out = ROOT / "results/reproduction"; out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    print("1/6 Cargando las dos hojas del Excel...")
    lines = load_or_cache(xlsx, processed)
    print(f"    {len(lines):,} líneas, hojas: {sorted(lines['SourceSheet'].unique())}")

    print("2/6 Perfil de calidad...")
    profile, checks = quality_profile(lines)
    dims = quality_dimensions(lines)  # mismo DataFrame que el notebook 02
    profile.to_csv(out / "quality_profile.csv")
    json.dump({"checks": checks, "dimensions": dims}, open(out / "quality.json", "w"), indent=2, default=float)

    print("3/6 Variables por factura...")
    invoice = build_invoice_features(lines)
    enriched = build_enriched_features(invoice, lines)
    invoice.to_pickle(processed / "invoice_features.pkl")
    enriched.to_pickle(processed / "invoice_features_enriched.pkl")

    print("4/6 Detectores sobre el conjunto completo...")
    _, if_base, _ = fit_isolation_forest(invoice, 0.03, 42)
    _, if_enr, _ = fit_isolation_forest(enriched, 0.03, 42, feature_cols=IF_ENRICHED_FEATURES)
    _, lof14, _ = fit_local_outlier_factor(enriched, 0.03, 20, feature_cols=ENRICHED_14_FEATURES)
    mad14, _ = statistical_baseline(enriched, feature_cols=ENRICHED_14_FEATURES, threshold=3.5)
    full = enriched[["InvoiceNo", "invoice_type"]].copy()
    full["if_base"] = if_base["if_anomaly"].to_numpy()
    full["if_base_score"] = if_base["if_score"].to_numpy()
    full["if_enriched"] = if_enr["if_anomaly"].to_numpy()
    full["lof14"] = lof14["lof_anomaly"].to_numpy()
    full["lof14_score"] = lof14["lof_score"].to_numpy()
    full["mad14"] = mad14["baseline_anomaly"].to_numpy()
    full["mad14_score"] = mad14["baseline_score"].to_numpy()
    full.to_csv(out / "full_dataset_flags.csv", index=False)

    print("5/6 Evaluación sintética (30.000 facturas, semilla 42)...")
    sample = invoice.sample(n=min(30000, len(invoice)), random_state=42).reset_index(drop=True)
    _, _, _, _, metrics = run_comparison(sample, contamination=0.03, random_state=42)
    metrics.to_csv(out / "synthetic_detection_metrics.csv", index=False)

    print("6/6 Sensibilidad de indicadores...")
    sel = set(sample["InvoiceNo"].astype(str))
    lines_sample = lines[lines["InvoiceNo"].astype(str).isin(sel)]
    _, s_if, _ = fit_isolation_forest(sample, 0.03, 42)
    _, s_lof, _ = fit_local_outlier_factor(sample, 0.03, 20)
    s_mad, _ = statistical_baseline(sample, threshold=3.5)
    sens = pd.concat([
        kpi_sensitivity(lines_sample, s_if, "if_anomaly", "Isolation Forest"),
        kpi_sensitivity(lines_sample, s_lof, "lof_anomaly", "LOF"),
        kpi_sensitivity(lines_sample, s_mad, "baseline_anomaly", "Z modificado"),
    ], ignore_index=True)
    sens.to_csv(out / "kpi_sensitivity.csv", index=False)
    pd.DataFrame({"InvoiceNo": sample["InvoiceNo"], "if": s_if["if_anomaly"],
                  "lof": s_lof["lof_anomaly"], "mad": s_mad["baseline_anomaly"]}
                 ).to_csv(out / "sample_flags.csv", index=False)

    # Comparación contra las cifras oficiales
    comp = []
    def add(name, official, got, tol):
        comp.append({"indicador": name, "oficial": official, "reproducido": got,
                     "coincide": abs(float(official) - float(got)) <= tol})
    add("Líneas", off.QUALITY["lines"], len(lines), 0)
    add("Facturas", off.QUALITY["invoices"], invoice["InvoiceNo"].nunique(), 0)
    add("Duplicados exactos", off.QUALITY["exact_duplicates"], checks["exact_duplicates"], 0)
    add("Cantidad negativa", off.QUALITY["negative_quantity_lines"], checks["quantity_negative"], 0)
    add("Sin cliente", off.QUALITY["missing_customer_lines"], int(lines["CustomerID"].isna().sum()), 0)
    add("Índice de calidad", off.QUALITY["quality_index"], round(dims["observed_quality_index"], 1), 0.05)
    add("IF base marcadas", 1609, int(full.if_base.sum()), 0)
    add("LOF 14 marcadas", 1607, int(full.lof14.sum()), 0)
    add("Z mod 14 marcadas", 21359, int(full.mad14.sum()), 0)
    for _, r in metrics.iterrows():
        name = {"Local Outlier Factor": "LOF", "Robust Z-score": "Z modificado (MAD)"}.get(r.model, r.model)
        o = off.SYNTHETIC.set_index("method").loc[name]
        add(f"F1 {name}", o.f1, round(r.f1, 3), 0.0005)
        add(f"VP {name}", o.tp, r.tp, 0)
    piv = sens.pivot(index="kpi", columns="scenario", values="difference_pct_of_observed")
    for _, o in off.KPI_SENSITIVITY.iterrows():
        for m in ("Isolation Forest", "LOF", "Z modificado"):
            add(f"KPI {o.kpi_es} {m}", o[m], round(piv.loc[o.kpi, m], 1), 0.05)
    comp = pd.DataFrame(comp)
    comp.to_csv(out / "comparison_with_official.csv", index=False)
    ok = int(comp.coincide.sum())
    print(f"\nCoinciden {ok} de {len(comp)} cifras con el artículo ({time.time()-t0:.0f} s).")
    if ok < len(comp):
        print(comp[~comp.coincide].to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
