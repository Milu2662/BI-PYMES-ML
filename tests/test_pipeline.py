from pathlib import Path

import pandas as pd
import pytest

from run_pipeline import STAGES, validate_input


def test_pipeline_stages_are_ordered_and_outputs_are_declared():
    names = [stage[1] for stage in STAGES]
    assert names[0] == "scripts_experimental_prioritization.py"
    assert names.index("scripts_experimental_amount_links.py") < names.index(
        "scripts_audit_invoice_link_candidates.py"
    )
    assert names.index("scripts_audit_multi_invoice_links.py") < names.index(
        "scripts_build_invoice_relation_review.py"
    )
    assert names[-1] == "scripts_build_integrated_audit.py"
    assert all(outputs for _, _, outputs in STAGES)


def test_pipeline_validates_compatible_excel(tmp_path):
    source = tmp_path / "retail.xlsx"
    pd.DataFrame({
        "Invoice": ["10001", "C10002"],
        "StockCode": ["P1", "P1"],
        "Description": ["Product", "Product"],
        "Quantity": [2, -2],
        "InvoiceDate": ["2011-01-01", "2011-01-02"],
        "Price": [5.0, 5.0],
        "CustomerID": [10, None],
        "Country": ["United Kingdom", "United Kingdom"],
    }).to_excel(source, index=False)

    validate_input(source)


def test_pipeline_rejects_missing_invoice_number(tmp_path):
    source = tmp_path / "missing_invoice.xlsx"
    pd.DataFrame({
        "Invoice": [None], "StockCode": ["P1"], "Description": ["Product"],
        "Quantity": [1], "InvoiceDate": ["2011-01-01"], "Price": [5.0],
        "CustomerID": [10], "Country": ["United Kingdom"],
    }).to_excel(source, index=False)

    with pytest.raises(ValueError, match="sin InvoiceNo"):
        validate_input(source)
