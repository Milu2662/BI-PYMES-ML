import numpy as np
import pandas as pd


def _missing_mask(series):
    """Treat nulls and blank text as missing values."""
    missing = series.isna()
    if pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series):
        blank = series.astype("string").str.strip().eq("").fillna(False)
        missing = missing | blank
    return missing


def quality_dimensions(df):
    """Calculate observable data-quality dimensions and an audit summary.

    Missing values contribute to completeness only. Rule-based validity is
    evaluated on present values, preventing the same missing value from
    being penalized a second time.
    """
    if not isinstance(df, pd.DataFrame):
        raise TypeError("La entrada debe ser un DataFrame de pandas.")
    if df.empty:
        raise ValueError("No es posible calcular calidad sobre un DataFrame vacío.")
    if len(df.columns) == 0:
        raise ValueError("El DataFrame no contiene columnas para evaluar.")

    missing_masks = {col: _missing_mask(df[col]) for col in df.columns}
    missing_cells = int(sum(mask.sum() for mask in missing_masks.values()))
    total_cells = int(len(df) * len(df.columns))
    completeness = 1 - missing_cells / total_cells

    duplicate_rows = int(df.duplicated().sum())
    uniqueness = 1 - duplicate_rows / len(df)

    # Rules apply only to present values. Negative quantities are permitted
    # because they may represent returns or reversals in transaction data.
    rule_details = {}
    total_checks = 0
    total_violations = 0

    rule_columns = {
        "Quantity": "positive_or_negative_nonzero_numeric_finite",
        "UnitPrice": "numeric_finite_nonnegative",
        "InvoiceDate": "valid_date"
    }

    for col, rule_name in rule_columns.items():
        if col not in df.columns:
            continue

        missing = missing_masks[col]
        present = ~missing
        values = df.loc[present, col]
        violations = pd.Series(False, index=values.index)

        if col in ("Quantity", "UnitPrice"):
            numeric = pd.to_numeric(values, errors="coerce")
            numeric_array = numeric.to_numpy(dtype="float64", na_value=np.nan)
            invalid_numeric = numeric.isna() | ~np.isfinite(numeric_array)
            violations = invalid_numeric
            if col == "Quantity":
                violations = violations | numeric.eq(0)
            else:
                violations = violations | numeric.lt(0)
        elif col == "InvoiceDate":
            parsed = pd.to_datetime(values, errors="coerce")
            violations = parsed.isna()

        checked_records = int(present.sum())
        violation_count = int(violations.sum())
        total_checks += checked_records
        total_violations += violation_count
        rule_details[col] = {
            "rule": rule_name,
            "checked_records": checked_records,
            "missing_records": int(missing.sum()),
            "violations": violation_count,
            "violation_rate": (violation_count / checked_records) if checked_records else 0.0
        }

    if total_checks == 0:
        validity = 1.0
    else:
        validity = 1 - total_violations / total_checks

    dims = {
        "completeness": float(np.clip(completeness, 0, 1)),
        "uniqueness": float(np.clip(uniqueness, 0, 1)),
        "rule_based_validity": float(np.clip(validity, 0, 1))
    }
    dims["observed_quality_index"] = float(
        100 * (
            0.4 * dims["completeness"]
            + 0.3 * dims["uniqueness"]
            + 0.3 * dims["rule_based_validity"]
        )
    )
    dims["audit"] = {
        "total_records": int(len(df)),
        "total_columns": int(len(df.columns)),
        "total_cells": total_cells,
        "missing_cells": missing_cells,
        "missing_cell_rate": missing_cells / total_cells,
        "duplicate_rows": duplicate_rows,
        "duplicate_row_rate": duplicate_rows / len(df),
        "total_rule_checks": int(total_checks),
        "total_rule_violations": int(total_violations),
        "rules": rule_details
    }
    return dims
