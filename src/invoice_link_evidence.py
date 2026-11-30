"""Clasificación explicable de evidencia entre pares de facturas."""
from __future__ import annotations

import pandas as pd


def classify_invoice_link_evidence(
    *, exact_line_match=False, amount_match=False, same_customer=False,
    customer_missing=False, days_between=None, same_country=False,
):
    if days_between is not None and pd.isna(days_between):
        days_between = None
    within_24h = days_between is not None and abs(float(days_between)) <= 1.0

    if exact_line_match:
        category = "Coincidencia exacta de líneas"
        explanation = (
            "Coincide StockCode, precio unitario y cantidad de signo opuesto; "
            "revisar el contexto antes de confirmar."
        )
    elif amount_match and same_customer and within_24h:
        category = "Coincidencia de importe, cliente y proximidad temporal"
        explanation = "Importes opuestos, mismo cliente y diferencia temporal de hasta 24 horas."
    elif amount_match and customer_missing and within_24h:
        category = "Coincidencia de importe con cliente incompleto"
        explanation = "Importes opuestos y proximidad temporal; falta cliente en al menos un lado."
    elif amount_match and same_customer:
        category = "Coincidencia de importe y cliente"
        explanation = "Importes opuestos y mismo cliente; proximidad temporal no confirmada."
    elif amount_match:
        category = "Coincidencia financiera solamente"
        explanation = "Importes opuestos sin evidencia suficiente de cliente o líneas."
    else:
        category = "Evidencia insuficiente"
        explanation = "No se identificó coincidencia financiera ni de líneas."

    return {
        "evidence_category": category,
        "exact_line_match": bool(exact_line_match),
        "amount_match": bool(amount_match),
        "same_customer": bool(same_customer),
        "customer_missing": bool(customer_missing),
        "within_24h": bool(within_24h),
        "same_country": bool(same_country),
        "evidence_explanation": explanation,
        "confirmation_status": "Candidato; requiere revisión humana",
    }


def classify_invoice_link_tables(amount_pairs, exact_line_pairs):
    required_amount = {
        "invoice_id_negative", "invoice_id_positive", "amount_difference",
        "same_customer", "customer_missing_on_either_side", "days_between",
    }
    required_exact = {
        "invoice_id_negative", "invoice_id_positive", "days_between",
        "same_customer", "customer_missing_on_either_side",
    }
    if not required_amount.issubset(amount_pairs.columns):
        raise ValueError("La tabla de importes no contiene las columnas requeridas.")
    if not required_exact.issubset(exact_line_pairs.columns):
        raise ValueError("La tabla de líneas no contiene las columnas requeridas.")

    keys = ["invoice_id_negative", "invoice_id_positive"]
    records = {}
    for _, row in amount_pairs.iterrows():
        key = (str(row[keys[0]]), str(row[keys[1]]))
        records[key] = {
            "amount_match": abs(float(row["amount_difference"])) <= 0.01,
            "same_customer": bool(row["same_customer"]),
            "customer_missing": bool(row["customer_missing_on_either_side"]),
            "days_between": row["days_between"],
            "same_country": bool(row.get("same_country", False)),
            "exact_line_match": False,
        }

    for _, row in exact_line_pairs.iterrows():
        key = (str(row[keys[0]]), str(row[keys[1]]))
        evidence = records.setdefault(key, {
            "amount_match": False,
            "same_customer": bool(row["same_customer"]),
            "customer_missing": bool(row["customer_missing_on_either_side"]),
            "days_between": row["days_between"],
            "same_country": bool(row.get("same_country", False)),
            "exact_line_match": False,
        })
        evidence["exact_line_match"] = True
        evidence["same_customer"] = (
            evidence["same_customer"] or bool(row["same_customer"])
        )
        evidence["customer_missing"] = (
            evidence["customer_missing"] or bool(row["customer_missing_on_either_side"])
        )
        evidence["same_country"] = (
            evidence["same_country"] or bool(row.get("same_country", False))
        )

    output = []
    for (negative_id, positive_id), evidence in records.items():
        output.append({
            "invoice_id_negative": negative_id,
            "invoice_id_positive": positive_id,
            **evidence,
            **classify_invoice_link_evidence(**evidence),
        })
    return pd.DataFrame(output).sort_values(
        ["evidence_category", "invoice_id_negative", "invoice_id_positive"]
    ).reset_index(drop=True)
