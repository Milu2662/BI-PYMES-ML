"""Pruebas de los módulos del tablero y del aislamiento de salidas del pipeline."""
import hashlib
import io
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src import official_results as off  # noqa: E402
from src.feature_engineering import invoice_composition, build_enriched_features, ENRICHED_14_FEATURES  # noqa: E402
from src.preprocessing import build_invoice_features, standardize_columns  # noqa: E402
from src.anomaly_service import run_detector, FEATURE_SETS  # noqa: E402
from src import data_service as ds  # noqa: E402

sys.path.insert(0, str(ROOT / "tools"))
from make_synthetic_excel import build as build_synthetic  # noqa: E402


@pytest.fixture(scope="module")
def synthetic_xlsx(tmp_path_factory):
    path = tmp_path_factory.mktemp("syn") / "synthetic.xlsx"
    with pd.ExcelWriter(path) as w:
        for name, df in build_synthetic().items():
            df.to_excel(w, sheet_name=name, index=False)
    return path


@pytest.fixture(scope="module")
def lines(synthetic_xlsx):
    from src.preprocessing import load_retail_excel
    return load_retail_excel(synthetic_xlsx)


def test_official_results_are_consistent():
    s = off.SYNTHETIC.set_index("method")
    # F1 = 2PR/(P+R) con los valores publicados
    for m in ["Isolation Forest", "LOF", "Z modificado (MAD)"]:
        p, r = s.loc[m, "precision"], s.loc[m, "recall"]
        assert abs(2 * p * r / (p + r) - s.loc[m, "f1"]) < 0.002
    # VP + FP = facturas marcadas; IF y LOF marcan 900
    assert s.loc["Isolation Forest", ["tp", "fp"]].sum() == 900
    assert s.loc["LOF", ["tp", "fp"]].sum() == 900
    assert s.loc["Z modificado (MAD)", ["tp", "fp"]].sum() == 12_315
    assert off.COMPOSITION["facturas"].sum() == off.QUALITY["invoices"]
    assert len(off.KPI_SENSITIVITY) == 7


def test_invoice_composition_types(lines):
    comp = invoice_composition(lines).set_index("InvoiceNo")
    assert comp.loc["600952", "invoice_type"] == "SPECIAL_ONLY"
    assert comp.loc["600001", "invoice_type"] in {"STANDARD_ONLY", "MIXED"}
    assert comp["special_line_share"].between(0, 1).all()
    assert {"share_POSTAGE", "share_MANUAL_ADJUSTMENT", "share_PLATFORM_FEE"}.issubset(comp.columns)


def test_enriched_features_keep_one_row_per_invoice(lines):
    inv = build_invoice_features(lines)
    enr = build_enriched_features(inv, lines)
    assert len(enr) == len(inv) == lines["InvoiceNo"].nunique()
    assert set(ENRICHED_14_FEATURES).issubset(enr.columns)
    assert enr.loc[enr.InvoiceNo == "C600902", "is_cancellation_invoice"].item()


@pytest.mark.parametrize("method", ["Isolation Forest", "LOF", "Z modificado"])
def test_run_detector_does_not_modify_input(lines, method):
    inv = build_enriched_features(build_invoice_features(lines), lines)
    before = inv.copy()
    run = run_detector(inv, method, FEATURE_SETS["Enriquecido (14 variables)"], contamination=0.05)
    pd.testing.assert_frame_equal(inv, before)
    res = run["result"]
    assert len(res) == len(inv) and set(res["flag"].unique()) <= {0, 1}
    if method != "Z modificado":
        assert abs(res["flag"].mean() - 0.05) < 0.02


def test_validate_excel_detects_missing_columns(synthetic_xlsx):
    assert ds.validate_excel(synthetic_xlsx.read_bytes()) == []
    bad = io.BytesIO()
    pd.DataFrame({"Invoice": ["1"], "Quantity": [1]}).to_excel(bad, index=False)
    problems = ds.validate_excel(bad.getvalue())
    assert any("Price" in p for p in problems)
    assert ds.validate_excel(b"no es un excel")


def test_bundle_builds_and_keeps_source(synthetic_xlsx, tmp_path, monkeypatch):
    monkeypatch.setattr(ds, "PROCESSED", tmp_path)
    digest = hashlib.sha256(synthetic_xlsx.read_bytes()).hexdigest()
    b = ds.build_bundle(synthetic_xlsx, use_cache=False)
    assert hashlib.sha256(synthetic_xlsx.read_bytes()).hexdigest() == digest == b.sha256
    assert {"if_flag", "lof_flag", "mad_flag", "n_methods"}.issubset(b.invoices.columns)
    assert b.invoices["n_methods"].between(0, 3).all()
    assert 0 < b.quality["observed_quality_index"] <= 100
    m = ds.monthly_summary(b.lines)
    assert m["revenue"].sum() == pytest.approx(b.lines["Revenue"].sum())


def test_pipeline_writes_only_to_output_dir(synthetic_xlsx, tmp_path):
    """Las 13 etapas deben escribir en la carpeta indicada y no tocar results/metrics."""
    default = ROOT / "results" / "metrics"
    before = {p.name: p.stat().st_mtime for p in default.glob("*")} if default.exists() else {}
    out = tmp_path / "metrics"
    digest = hashlib.sha256(synthetic_xlsx.read_bytes()).hexdigest()
    proc = subprocess.run([sys.executable, str(ROOT / "run_pipeline.py"), "--input", str(synthetic_xlsx),
                           "--output-dir", str(out)], cwd=ROOT, capture_output=True, text=True, timeout=900)
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]
    assert (out / "pipeline_run_manifest.json").exists()
    assert (out / "integrated_audit_summary.json").exists()
    after = {p.name: p.stat().st_mtime for p in default.glob("*")} if default.exists() else {}
    assert before == after
    assert hashlib.sha256(synthetic_xlsx.read_bytes()).hexdigest() == digest


def test_dashboard_pages_render(synthetic_xlsx):
    """Cada página del tablero se ejecuta sin excepciones con el Excel sintético."""
    from streamlit.testing.v1 import AppTest
    pages = sorted((ROOT / "dashboard" / "views").glob("*.py"))
    assert len(pages) == 9
    for page in pages:
        at = AppTest.from_file(str(page), default_timeout=300)
        at.session_state["source_path"] = str(synthetic_xlsx)
        at.run()
        assert not at.exception, f"{page.name}: {at.exception}"
