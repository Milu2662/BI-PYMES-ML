"""Carga y preparación de datos para el tablero.

Lee el Excel de Online Retail II (las dos hojas), construye las variables por
factura y guarda copias de trabajo en data/processed/. El Excel original nunca
se modifica.
"""
from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from .preprocessing import load_retail_excel, standardize_columns, build_invoice_features, quality_profile
from .reliability import quality_dimensions
from .feature_engineering import build_enriched_features, IF_ENRICHED_FEATURES, ENRICHED_14_FEATURES
from .anomaly_detection import fit_isolation_forest, fit_local_outlier_factor, statistical_baseline

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
DEFAULT_XLSX = RAW / "online_retail_II.xlsx"
REQUIRED = ["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country"]


@dataclass
class Bundle:
    lines: pd.DataFrame
    invoices: pd.DataFrame          # variables base + enriquecidas + marcas de la configuración del artículo
    profile: pd.DataFrame
    checks: dict
    quality: dict
    source: str
    sha256: str
    extra: dict = field(default_factory=dict)


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def validate_excel(data: bytes) -> list[str]:
    """Revisa que un Excel cargado tenga la estructura de Online Retail II.

    Devuelve la lista de problemas encontrados (vacía si está bien).
    """
    problems = []
    try:
        sheets = pd.read_excel(io.BytesIO(data), sheet_name=None, nrows=5)
    except Exception as exc:  # archivo dañado o que no es Excel
        return [f"No se pudo leer el archivo como Excel: {exc}"]
    if not sheets:
        return ["El archivo no tiene hojas."]
    for name, frame in sheets.items():
        cols = {str(c).strip().replace(" ", "") for c in frame.columns}
        aliases = {"Invoice": {"Invoice", "InvoiceNo"}, "Price": {"Price", "UnitPrice"},
                   "Customer ID": {"CustomerID", "Customer_ID"}}
        for req in REQUIRED:
            options = aliases.get(req, {req.replace(" ", "")})
            if not cols & options:
                problems.append(f"Hoja '{name}': falta la columna {req}.")
    return problems


def _flags_for_article_config(inv: pd.DataFrame) -> pd.DataFrame:
    """Aplica los detectores con la configuración del artículo al conjunto completo."""
    import warnings
    warnings.filterwarnings("ignore", message="Duplicate values are leading")
    out = inv.copy()
    _, a, _ = fit_isolation_forest(out, 0.03, 42)
    out["if_flag"], out["if_score"] = a["if_anomaly"].to_numpy(), a["if_score"].to_numpy()
    _, b, _ = fit_isolation_forest(out, 0.03, 42, feature_cols=IF_ENRICHED_FEATURES)
    out["if_enr_flag"], out["if_enr_score"] = b["if_anomaly"].to_numpy(), b["if_score"].to_numpy()
    _, c, _ = fit_local_outlier_factor(out, 0.03, 20, feature_cols=ENRICHED_14_FEATURES)
    out["lof_flag"], out["lof_score"] = c["lof_anomaly"].to_numpy(), c["lof_score"].to_numpy()
    d, _ = statistical_baseline(out, feature_cols=ENRICHED_14_FEATURES, threshold=3.5)
    out["mad_flag"], out["mad_score"] = d["baseline_anomaly"].to_numpy(), d["baseline_score"].to_numpy()
    out["n_methods"] = out[["if_flag", "lof_flag", "mad_flag"]].sum(axis=1)
    return out


def build_bundle(xlsx: Path, use_cache: bool = True) -> Bundle:
    """Construye todo lo que necesita el tablero a partir de un Excel."""
    xlsx = Path(xlsx)
    digest = sha256_of(xlsx)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    cache = PROCESSED / f"dashboard_bundle_{digest[:12]}.pkl"
    if use_cache and cache.exists():
        return pd.read_pickle(cache)
    lines = load_retail_excel(xlsx)
    profile, checks = quality_profile(lines)
    quality = quality_dimensions(lines)
    inv = build_invoice_features(lines)
    inv = build_enriched_features(inv, lines)
    inv = _flags_for_article_config(inv)
    bundle = Bundle(lines=lines, invoices=inv, profile=profile, checks=checks, quality=quality,
                    source=xlsx.name, sha256=digest)
    pd.to_pickle(bundle, cache)
    if sha256_of(xlsx) != digest:
        raise RuntimeError("El archivo de entrada cambió durante el procesamiento.")
    return bundle


def monthly_summary(lines: pd.DataFrame) -> pd.DataFrame:
    d = lines.dropna(subset=["InvoiceDate"]).copy()
    d["month"] = d["InvoiceDate"].dt.to_period("M").dt.to_timestamp()
    d["is_cancel"] = d["InvoiceNo"].astype("string").str.startswith("C", na=False)
    g = d.groupby("month").agg(
        revenue=("Revenue", "sum"),
        lines=("InvoiceNo", "size"),
        invoices=("InvoiceNo", "nunique"),
        customers=("CustomerID", "nunique"),
        quantity=("Quantity", "sum"),
        cancel_lines=("is_cancel", "sum"),
    ).reset_index()
    canc = d[d.is_cancel].groupby("month").InvoiceNo.nunique().rename("cancel_invoices")
    g = g.merge(canc, on="month", how="left").fillna({"cancel_invoices": 0})
    return g


def rule_validity_table(lines: pd.DataFrame, checks: dict) -> pd.DataFrame:
    """Registros válidos e inválidos por regla, sin borrar nada."""
    n = len(lines)
    rows = [
        ("Cantidad distinta de cero", int((lines.Quantity == 0).sum())),
        ("Precio unitario no negativo", int((lines.UnitPrice < 0).sum())),
        ("Fecha válida", int(lines.InvoiceDate.isna().sum())),
        ("Línea no duplicada", int(checks["exact_duplicates"])),
        ("Cliente identificado", int(lines.CustomerID.isna().sum())),
        ("Cantidad positiva (venta)", int((lines.Quantity < 0).sum())),
        ("Factura no cancelada", int(lines.InvoiceNo.astype("string").str.startswith("C", na=False).sum())),
    ]
    df = pd.DataFrame(rows, columns=["regla", "no_cumple"])
    df["cumple"] = n - df["no_cumple"]
    df["pct_no_cumple"] = df["no_cumple"] / n * 100
    df["tipo"] = ["Validez", "Validez", "Validez", "Unicidad", "Completitud", "Contexto comercial", "Contexto comercial"]
    return df
