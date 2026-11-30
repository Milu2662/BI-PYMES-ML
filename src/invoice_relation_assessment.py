"""Evaluación auditable de relaciones candidatas entre facturas.

No confirma reversos ni modifica registros. Las etiquetas describen la evidencia
observada para orientar revisión humana.
"""
from __future__ import annotations

import pandas as pd


def assess_invoice_relation(row: pd.Series | dict) -> dict:
    """Clasifica un par usando evidencia de líneas, productos y multiplicidad."""
    get = row.get
    exact_groups = int(get("exact_line_groups", 0) or 0)
    degree_negative = int(get("degree_negative", 0) or 0)
    degree_positive = int(get("degree_positive", 0) or 0)
    multi = degree_negative > 1 or degree_positive > 1
    amount_value = get("amount_match", None)
    if amount_value is None or pd.isna(amount_value):
        difference = get("amount_difference", float("inf"))
        amount_match = pd.notna(difference) and abs(float(difference)) <= 0.01
    else:
        amount_match = bool(amount_value)
    product_overlap = bool(get("product_overlap_flag", False))

    if exact_groups > 0 and multi:
        category = "Coincidencia exacta de líneas en relación múltiple"
        rationale = (
            "Hay al menos una línea con producto, precio y cantidad opuesta, "
            "pero una o ambas facturas tienen varias contrapartes candidatas."
        )
    elif exact_groups > 0:
        category = "Candidato a reversión por líneas"
        rationale = (
            "Existe coincidencia de producto, precio unitario y cantidad opuesta. "
            "Debe verificarse el documento y el contexto de la transacción."
        )
    elif multi:
        category = "Relación financiera múltiple ambigua"
        rationale = (
            "Una o ambas facturas tienen más de una contraparte por importe; "
            "no se debe asignar una relación uno-a-uno automáticamente."
        )
    elif amount_match and product_overlap:
        category = "Coincidencia financiera con solapamiento de productos"
        rationale = (
            "Los importes coinciden en valor absoluto y hay productos comunes, "
            "pero no se encontró coincidencia exacta de línea."
        )
    elif amount_match:
        category = "Coincidencia financiera sin productos comunes"
        rationale = (
            "Los importes coinciden en valor absoluto, pero los conjuntos de "
            "productos no presentan intersección. Puede ser un ajuste financiero."
        )
    else:
        category = "Evidencia no concluyente"
        rationale = "La evidencia disponible no permite caracterizar la relación."

    return {
        "relation_review_category": category,
        "relation_review_rationale": rationale,
        "multiple_counterparty_flag": bool(multi),
        "review_required": True,
        "automatic_reversal_decision": False,
    }


def build_relation_review_table(pair_similarity: pd.DataFrame,
                                multi_counterparty: pd.DataFrame) -> pd.DataFrame:
    """Combina similitud de pares y grado del grafo sin perder pares originales."""
    pair_keys = ["invoice_id_negative", "invoice_id_positive"]
    degree = multi_counterparty[["InvoiceNo", "amount_candidate_degree"]].copy()
    degree["InvoiceNo"] = degree["InvoiceNo"].astype(str)
    negative = degree.rename(columns={
        "InvoiceNo": "invoice_id_negative",
        "amount_candidate_degree": "degree_negative",
    })
    positive = degree.rename(columns={
        "InvoiceNo": "invoice_id_positive",
        "amount_candidate_degree": "degree_positive",
    })
    result = pair_similarity.copy()
    for key in pair_keys:
        result[key] = result[key].astype(str)
    result = result.merge(negative, on="invoice_id_negative", how="left", validate="many_to_one")
    result = result.merge(positive, on="invoice_id_positive", how="left", validate="many_to_one")
    result[["degree_negative", "degree_positive"]] = result[[
        "degree_negative", "degree_positive"
    ]].fillna(0).astype(int)
    labels = result.apply(assess_invoice_relation, axis=1, result_type="expand")
    return pd.concat([result, labels], axis=1)
