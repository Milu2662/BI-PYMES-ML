"""Cifras oficiales del artículo (ejecución en Google Colab, notebooks 01 a 06).

Estas cifras son la referencia del artículo y el tablero las muestra aparte de
cualquier ejecución interactiva. No se recalculan ni se editan aquí.
"""
import pandas as pd

QUALITY = {
    "lines": 1_067_371,
    "invoices": 53_628,
    "cancellation_invoices": 8_292,
    "cancellation_invoice_pct": 15.5,
    "missing_customer_lines": 243_007,
    "missing_customer_pct": 22.8,
    "exact_duplicates": 12_133,
    "exact_duplicates_pct": 1.1,
    "negative_quantity_lines": 22_950,
    "negative_quantity_pct": 2.2,
    "completeness": 0.977,
    "uniqueness": 0.989,
    "validity": 0.999,
    "quality_index": 98.7,
}

FULL_DATASET = {
    "if_flagged": 1_609,
    "lof_flagged": 1_607,
    "mad_flagged": 21_359,
    "mad_flagged_pct": 39.8,
    "if_cancellation_share_pct": 33.0,
    "base_enriched_overlap": 932,
    "base_enriched_overlap_pct": 57.9,
}

COMPOSITION = pd.DataFrame([
    {"invoice_type": "STANDARD_ONLY", "tipo": "Solo productos", "facturas": 48_203, "base_pct": 1.1, "enriquecido_pct": 0.2},
    {"invoice_type": "MIXED", "tipo": "Mixta", "facturas": 3_994, "base_pct": 10.3, "enriquecido_pct": 4.3},
    {"invoice_type": "SPECIAL_ONLY", "tipo": "Solo códigos especiales", "facturas": 1_431, "base_pct": 46.1, "enriquecido_pct": 92.2},
])

SYNTHETIC = pd.DataFrame([
    {"method": "Isolation Forest", "precision": 0.041, "recall": 0.041, "f1": 0.041, "tp": 37, "fp": 863},
    {"method": "LOF", "precision": 0.196, "recall": 0.196, "f1": 0.196, "tp": 176, "fp": 724},
    {"method": "Z modificado (MAD)", "precision": 0.059, "recall": 0.813, "f1": 0.111, "tp": 732, "fp": 11_583},
    {"method": "Azar (valor esperado)", "precision": 0.030, "recall": 0.030, "f1": 0.030, "tp": 27, "fp": 873},
])
SYNTHETIC_SETUP = {"sample": 30_000, "altered": 900, "seed": 42, "features": 9}

KPI_SENSITIVITY = pd.DataFrame([
    {"kpi": "recorded_revenue", "kpi_es": "Ingreso registrado", "Isolation Forest": 23.0, "LOF": 2.3, "Z modificado": 62.1},
    {"kpi": "quantity_sum", "kpi_es": "Cantidad total", "Isolation Forest": 25.8, "LOF": 7.7, "Z modificado": 63.1},
    {"kpi": "mean_unit_price", "kpi_es": "Precio unitario medio", "Isolation Forest": 31.3, "LOF": 2.3, "Z modificado": 34.7},
    {"kpi": "records", "kpi_es": "Líneas de transacción", "Isolation Forest": 14.2, "LOF": 1.0, "Z modificado": 55.2},
    {"kpi": "cancellation_lines", "kpi_es": "Líneas de cancelación", "Isolation Forest": 5.2, "LOF": 9.5, "Z modificado": 42.0},
    {"kpi": "invoices", "kpi_es": "Facturas", "Isolation Forest": 3.0, "LOF": 3.0, "Z modificado": 39.7},
    {"kpi": "customers", "kpi_es": "Clientes", "Isolation Forest": 0.7, "LOF": 0.4, "Z modificado": 15.7},
])

KPI_LABELS = dict(zip(KPI_SENSITIVITY.kpi, KPI_SENSITIVITY.kpi_es))
