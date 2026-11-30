"""Punto de entrada único para ejecutar el flujo analítico completo de BI-PYMES-ML.

Uso:
    .venv/bin/python run_pipeline.py
    .venv/bin/python run_pipeline.py --input /ruta/al/archivo.xlsx

El archivo fuente se lee, nunca se modifica. Los resultados se regeneran en
results/metrics. El proceso se detiene ante el primer error y registra un
manifiesto de ejecución.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT_INPUT = ROOT / "data/raw/online_retail_II.xlsx"
METRICS = Path(os.environ.get("BI_PYMES_ML_METRICS", ROOT / "results/metrics"))

STAGES = [
    ("Detección y priorización", "scripts_experimental_prioritization.py", [
        "invoice_anomaly_priority_ranking.csv",
        "top_k_detector_counts.csv",
        "top_k_detector_overlap.csv",
        "detector_flag_agreement_distribution.csv",
    ]),
    ("Coincidencias exactas de líneas", "scripts_experimental_invoice_links.py", [
        "invoice_exact_reversal_candidates.csv",
        "invoice_reversal_candidate_pairs.csv",
    ]),
    ("Coincidencias por importe", "scripts_experimental_amount_links.py", [
        "invoice_amount_reversal_candidates.csv",
    ]),
    ("Auditoría contextual de importes", "scripts_audit_invoice_link_candidates.py", [
        "invoice_amount_link_evidence_audit.csv",
        "invoice_amount_link_window_sensitivity.csv",
    ]),
    ("Similitud de productos y red de relaciones", "scripts_audit_multi_invoice_links.py", [
        "invoice_link_product_similarity.csv",
        "invoice_link_multi_counterparty_audit.csv",
        "invoice_link_candidate_components.csv",
    ]),
    ("Clasificación de relaciones", "scripts_build_invoice_relation_review.py", [
        "invoice_relation_review_classified.csv",
    ]),
    ("Evidencia de facturas prioritarias", "scripts_invoice_review_evidence.py", [
        "invoice_review_evidence_top100.csv",
    ]),
    ("Expedientes de revisión", "scripts_build_invoice_review_dossiers.py", [
        "invoice_review_dossiers_top100.csv",
        "invoice_review_related_pairs_top100.csv",
        "invoice_review_transaction_lines_top100.csv",
    ]),
    ("Auditoría de vínculos de expedientes", "scripts_audit_review_dossier_links.py", [
        "invoice_review_dossier_link_counts.csv",
    ]),
    ("Clasificación explicable de evidencia", "scripts_classify_invoice_link_evidence.py", [
        "invoice_link_evidence_classified.csv",
    ]),
    ("Expedientes enriquecidos", "scripts_build_enriched_invoice_dossiers.py", [
        "invoice_review_dossiers_enriched_top100.csv",
    ]),
    ("Sensibilidad de ponderaciones experimental", "scripts_experimental_priority_weights.py", [
        "priority_weight_sensitivity.csv",
        "priority_weight_rankings.csv",
    ]),
    ("Auditoría integrada y sensibilidad KPI", "scripts_build_integrated_audit.py", [
        "integrated_data_quality_and_kpis.json",
        "invoice_kpi_contributions.csv",
        "integrated_invoice_audit.csv",
        "integrated_kpi_sensitivity.csv",
        "integrated_audit_summary.json",
    ]),
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_input(path: Path) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"No se encontró el Excel de entrada: {path}")
    if path.suffix.lower() not in {".xlsx", ".xls"}:
        raise ValueError("El archivo de entrada debe ser .xlsx o .xls.")
    from src.preprocessing import load_retail_excel
    frame = load_retail_excel(path)
    if frame.empty:
        raise ValueError("El archivo Excel no contiene transacciones.")
    required = {"InvoiceNo", "StockCode", "Description", "Quantity", "InvoiceDate",
                "UnitPrice", "CustomerID", "Country", "Revenue"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"El archivo no cumple el esquema esperado: {sorted(missing)}")
    if frame["InvoiceNo"].isna().any():
        raise ValueError("Se encontraron transacciones sin InvoiceNo; se detiene el flujo.")
    if frame["InvoiceNo"].astype("string").str.strip().eq("").any():
        raise ValueError("Se encontraron InvoiceNo vacíos; se detiene el flujo.")
    print(f"Entrada validada: {len(frame):,} líneas, "
          f"{frame['InvoiceNo'].nunique():,} facturas, {len(frame.columns)} columnas.", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Ejecuta BI-PYMES-ML de principio a fin.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT,
                        help="Excel compatible con Online Retail II (por defecto data/raw/online_retail_II.xlsx).")
    parser.add_argument("--output-dir", type=Path, default=None,
                        help="Carpeta de resultados (por defecto results/metrics). Úsala para pruebas aisladas.")
    args = parser.parse_args()
    source = args.input.expanduser().resolve()
    global METRICS
    if args.output_dir is not None:
        METRICS = args.output_dir.expanduser().resolve()
    print(f"Resultados en: {METRICS}", flush=True)

    print("=" * 72, flush=True)
    print("BI-PYMES-ML | EJECUCIÓN INTEGRAL", flush=True)
    print("=" * 72, flush=True)
    validate_input(source)
    source_hash_before = sha256(source)
    METRICS.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env["BI_PYMES_ML_DATA"] = str(source)
    env["BI_PYMES_ML_METRICS"] = str(METRICS)
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    python = sys.executable
    manifest = {
        "project": "BI-PYMES-ML",
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "input_file": str(source),
        "input_sha256_before": source_hash_before,
        "stages": [],
        "status": "running",
        "source_modified_by_pipeline": False,
    }
    manifest_path = METRICS / "pipeline_run_manifest.json"

    try:
        for index, (label, script, expected_files) in enumerate(STAGES, start=1):
            script_path = ROOT / script
            if not script_path.is_file():
                raise FileNotFoundError(f"No existe el script requerido: {script_path}")
            print(f"\n[{index}/{len(STAGES)}] {label}", flush=True)
            started = time.monotonic()
            completed = subprocess.run(
                [python, "-u", str(script_path)], cwd=ROOT, env=env,
                text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            )
            output = completed.stdout or ""
            if output:
                print(output.rstrip(), flush=True)
            elapsed = round(time.monotonic() - started, 2)
            missing_outputs = [name for name in expected_files if not (METRICS / name).is_file()]
            stage = {
                "stage": label,
                "script": script,
                "exit_code": completed.returncode,
                "elapsed_seconds": elapsed,
                "expected_outputs": expected_files,
                "missing_outputs": missing_outputs,
            }
            manifest["stages"].append(stage)
            if completed.returncode != 0:
                stage["error"] = "El script terminó con código distinto de cero."
                raise RuntimeError(f"Falló la etapa '{label}' (código {completed.returncode}).")
            if missing_outputs:
                raise RuntimeError(f"La etapa '{label}' no generó: {missing_outputs}")
            print(f"Etapa completada en {elapsed:.1f}s; salidas verificadas.", flush=True)
            manifest["updated_at_utc"] = datetime.now(timezone.utc).isoformat()
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

        source_hash_after = sha256(source)
        if source_hash_after != source_hash_before:
            raise RuntimeError("La huella del archivo fuente cambió durante la ejecución.")
        summary_path = METRICS / "integrated_audit_summary.json"
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        if summary.get("source_records_changed") is not False:
            raise RuntimeError("La auditoría integrada no confirma la inmutabilidad de los registros fuente.")
        if summary.get("integrated_invoice_rows") != summary.get("source_invoices"):
            raise RuntimeError("El consolidado no conserva el total de facturas.")

        manifest.update({
            "status": "completed",
            "finished_at_utc": datetime.now(timezone.utc).isoformat(),
            "input_sha256_after": source_hash_after,
            "source_hash_unchanged": True,
            "integrated_summary": summary,
        })
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        print("\n" + "=" * 72, flush=True)
        print("FLUJO COMPLETADO Y VALIDADO", flush=True)
        print(f"Facturas integradas: {summary['integrated_invoice_rows']:,}", flush=True)
        print(f"Pares de relaciones candidatos: {summary['classified_relation_pairs']:,}", flush=True)
        print(f"Facturas en expedientes con relaciones: {summary['invoices_with_relations']:,}", flush=True)
        print(f"Índice de calidad: {summary['quality_index']:.4f}/100", flush=True)
        print("Archivo fuente: huella SHA-256 idéntica antes y después.", flush=True)
        print(f"Manifiesto: {manifest_path}", flush=True)
        return 0
    except Exception as exc:
        manifest.update({
            "status": "failed",
            "failed_at_utc": datetime.now(timezone.utc).isoformat(),
            "error": str(exc),
        })
        try:
            manifest["input_sha256_after_failure"] = sha256(source)
            manifest["source_hash_unchanged"] = manifest["input_sha256_after_failure"] == source_hash_before
        except OSError:
            manifest["source_hash_unchanged"] = None
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nERROR: {exc}", file=sys.stderr, flush=True)
        print(f"Manifiesto parcial: {manifest_path}", file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
