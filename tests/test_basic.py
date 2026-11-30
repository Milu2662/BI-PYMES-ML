import numpy as np
import pandas as pd
import pytest

from src.preprocessing import build_invoice_features
from src.reliability import quality_dimensions
from src.kpi_calculation import calculate_kpis


def test_quality_index_range():
    d = pd.DataFrame({
        "Quantity": [1, 2],
        "UnitPrice": [10, 20],
        "InvoiceDate": pd.to_datetime(["2020-01-01", "2020-01-02"])
    })
    result = quality_dimensions(d)
    assert 0 <= result["observed_quality_index"] <= 100


def test_quality_audit():
    d = pd.DataFrame({
        "Quantity": [1, 0, 2],
        "UnitPrice": [10, 20, -5],
        "InvoiceDate": pd.to_datetime(["2020-01-01", None, "2020-01-03"])
    })
    result = quality_dimensions(d)
    assert result["audit"]["total_records"] == 3
    assert result["audit"]["total_rule_violations"] == 2
    assert result["audit"]["missing_cells"] == 1


def test_empty_dataframe():
    with pytest.raises(ValueError):
        quality_dimensions(pd.DataFrame())


def test_invoice_aggregation():
    d = pd.DataFrame({
        "InvoiceNo": ["A", "A", "B"], "Quantity": [1, 2, 1],
        "UnitPrice": [10, 5, 20], "Revenue": [10, 10, 20],
        "InvoiceDate": pd.to_datetime(["2020-01-01"] * 3),
        "CustomerID": [1, 1, 2], "Country": ["UK", "UK", "UK"]
    })
    assert len(build_invoice_features(d)) == 2


def test_kpi_calculation():
    d = pd.DataFrame({
        "InvoiceNo": ["A", "A", "B"], "CustomerID": [1, 1, 2],
        "Revenue": [10, 20, 30], "Quantity": [1, 2, 3],
        "UnitPrice": [10, 10, 10]
    })
    result = calculate_kpis(d)
    assert result["records"] == 3
    assert result["invoices"] == 2
    assert result["customers"] == 2
    assert result["recorded_revenue"] == 60


def test_negative_quantity_is_allowed_for_returns():
    d = pd.DataFrame({
        "Quantity": [2, -1], "UnitPrice": [5, 5],
        "InvoiceDate": ["2020-01-01", "2020-01-02"]
    })
    result = quality_dimensions(d)
    assert result["audit"]["rules"]["Quantity"]["violations"] == 0


def test_blank_identifiers_count_as_missing_for_completeness():
    d = pd.DataFrame({
        "InvoiceNo": ["A", "  "], "StockCode": ["P1", "P2"],
        "Quantity": [1, 2], "UnitPrice": [3, 4],
        "InvoiceDate": ["2020-01-01", "2020-01-02"]
    })
    result = quality_dimensions(d)
    assert result["audit"]["missing_cells"] == 1
    assert result["completeness"] == pytest.approx(0.9)


def test_invalid_numeric_and_infinite_values_are_violations():
    d = pd.DataFrame({
        "Quantity": [1, "not-a-number", np.inf],
        "UnitPrice": [2, -1, 3], "InvoiceDate": ["2020-01-01"] * 3
    })
    result = quality_dimensions(d)
    assert result["audit"]["rules"]["Quantity"]["violations"] == 2
    assert result["audit"]["rules"]["UnitPrice"]["violations"] == 1


def test_missing_optional_customer_id_only_affects_completeness():
    d = pd.DataFrame({
        "Quantity": [1, 2], "UnitPrice": [5, 6],
        "InvoiceDate": ["2020-01-01", "2020-01-02"],
        "CustomerID": [10, np.nan]
    })
    result = quality_dimensions(d)
    assert result["audit"]["missing_cells"] == 1
    assert result["audit"]["total_rule_violations"] == 0


def test_anomaly_prioritization_uses_percentiles_and_keeps_all_invoices():
    from src.prioritization import build_anomaly_prioritization

    invoices = pd.DataFrame({"InvoiceNo": ["A", "B", "C"]})
    isolation = pd.DataFrame({
        "InvoiceNo": ["A", "B", "C"], "if_score": [0.1, 0.5, 0.9],
        "if_anomaly": [0, 0, 1],
    })
    lof = pd.DataFrame({
        "InvoiceNo": ["A", "B", "C"], "lof_score": [1.0, 2.0, 3.0],
        "lof_anomaly": [1, 0, 0],
    })
    result = build_anomaly_prioritization(
        invoices, {"Isolation Forest": isolation, "LOF": lof}
    )
    assert len(result) == 3
    assert set(result["InvoiceNo"]) == {"A", "B", "C"}
    assert result.iloc[0]["InvoiceNo"] == "C"
    assert result.set_index("InvoiceNo").loc["A", "detectors_flagged"] == 1
    assert result.set_index("InvoiceNo").loc["C", "detectors_flagged"] == 1
    assert result["priority_score"].between(0, 1).all()


def test_anomaly_prioritization_rejects_duplicate_invoice_keys():
    from src.prioritization import build_anomaly_prioritization

    invoices = pd.DataFrame({"InvoiceNo": ["A", "A"]})
    with pytest.raises(ValueError, match="una fila por factura"):
        build_anomaly_prioritization(invoices, {"Isolation Forest": pd.DataFrame()})


def test_anomaly_prioritization_requires_score_and_flag_columns():
    from src.prioritization import build_anomaly_prioritization

    invoices = pd.DataFrame({"InvoiceNo": ["A"]})
    incomplete = pd.DataFrame({"InvoiceNo": ["A"], "if_score": [0.5]})
    with pytest.raises(ValueError, match="faltan columnas"):
        build_anomaly_prioritization(invoices, {"Isolation Forest": incomplete})


def test_invoice_link_evidence_classifies_exact_lines_separately():
    from src.invoice_link_evidence import classify_invoice_link_evidence

    result = classify_invoice_link_evidence(
        exact_line_match=True, amount_match=True, same_customer=True,
        customer_missing=False, days_between=0.01, same_country=True,
    )
    assert result["evidence_category"] == "Coincidencia exacta de líneas"
    assert result["confirmation_status"] == "Candidato; requiere revisión humana"


def test_invoice_link_evidence_marks_incomplete_customer():
    from src.invoice_link_evidence import classify_invoice_link_evidence

    result = classify_invoice_link_evidence(
        amount_match=True, same_customer=False, customer_missing=True,
        days_between=1 / 1440, same_country=True,
    )
    assert result["evidence_category"] == "Coincidencia de importe con cliente incompleto"
    assert result["within_24h"] is True


def test_invoice_link_evidence_does_not_promote_amount_only():
    from src.invoice_link_evidence import classify_invoice_link_evidence

    result = classify_invoice_link_evidence(
        amount_match=True, days_between=6.0, same_country=False,
    )
    assert result["evidence_category"] == "Coincidencia financiera solamente"


def test_invoice_link_tables_deduplicate_pairs_and_merge_evidence():
    from src.invoice_link_evidence import classify_invoice_link_tables

    amount = pd.DataFrame([{
        "invoice_id_negative": "C1", "invoice_id_positive": "1",
        "amount_difference": 0.0, "same_customer": True,
        "customer_missing_on_either_side": False, "days_between": 0.01,
        "same_country": True,
    }])
    exact = pd.DataFrame([{
        "invoice_id_negative": "C1", "invoice_id_positive": "1",
        "days_between": 0.01, "same_customer": True,
        "customer_missing_on_either_side": False, "same_country": True,
    }, {
        "invoice_id_negative": "C1", "invoice_id_positive": "1",
        "days_between": 0.01, "same_customer": True,
        "customer_missing_on_either_side": False, "same_country": True,
    }])
    result = classify_invoice_link_tables(amount, exact)
    assert len(result) == 1
    assert result.iloc[0]["exact_line_match"] is True or bool(result.iloc[0]["exact_line_match"])
    assert result.iloc[0]["evidence_category"] == "Coincidencia exacta de líneas"


def test_relation_assessment_uses_amount_difference_when_flag_missing():
    from src.invoice_relation_assessment import assess_invoice_relation

    result = assess_invoice_relation({
        "amount_difference": 0.0,
        "product_overlap_flag": False,
        "degree_negative": 1,
        "degree_positive": 1,
    })
    assert result["relation_review_category"] == "Coincidencia financiera sin productos comunes"
    assert result["automatic_reversal_decision"] is False


def test_relation_assessment_marks_multiple_counterparties_ambiguous():
    from src.invoice_relation_assessment import assess_invoice_relation

    result = assess_invoice_relation({
        "amount_match": True,
        "exact_line_groups": 0,
        "degree_negative": 1,
        "degree_positive": 2,
    })
    assert result["relation_review_category"] == "Relación financiera múltiple ambigua"
    assert result["multiple_counterparty_flag"] is True


def test_relation_assessment_never_confirms_automatic_reversal():
    from src.invoice_relation_assessment import assess_invoice_relation

    result = assess_invoice_relation({
        "amount_match": True,
        "exact_line_groups": 1,
        "degree_negative": 1,
        "degree_positive": 1,
    })
    assert result["relation_review_category"] == "Candidato a reversión por líneas"
    assert result["automatic_reversal_decision"] is False


def test_dossier_enrichment_adds_both_sides_without_duplicate_dossiers():
    import pandas as pd
    from src.invoice_dossier_enrichment import enrich_dossiers_with_relations

    dossiers = pd.DataFrame({"InvoiceNo": ["N1", "P1"], "priority_rank": [1, 2]})
    relations = pd.DataFrame([{
        "invoice_id_negative": "N1", "invoice_id_positive": "P1",
        "relation_review_category": "Coincidencia financiera sin productos comunes",
        "relation_review_rationale": "Importe igual; productos distintos.",
        "stock_jaccard": 0.0, "description_jaccard": 0.0,
        "degree_negative": 1, "degree_positive": 1,
        "multiple_counterparty_flag": False,
        "automatic_reversal_decision": False,
    }])
    result = enrich_dossiers_with_relations(dossiers, relations)
    assert len(result) == 2
    assert result["classified_relation_count"].tolist() == [1, 1]
    assert result["related_invoice_ids"].tolist() == ["P1", "N1"]
    assert not result["automatic_reversal_decision"].any()


def test_dossier_enrichment_marks_multiple_counterparty_only_on_invoice_with_multiple_links():
    import pandas as pd
    from src.invoice_dossier_enrichment import enrich_dossiers_with_relations

    dossiers = pd.DataFrame({"InvoiceNo": ["N1", "P1", "P2"]})
    relations = pd.DataFrame([
        {"invoice_id_negative": "N1", "invoice_id_positive": "P1",
         "relation_review_category": "Relación financiera múltiple ambigua",
         "relation_review_rationale": "N1 tiene dos contrapartes.",
         "stock_jaccard": 0.0, "description_jaccard": 0.0,
         "degree_negative": 2, "degree_positive": 1,
         "multiple_counterparty_flag": True, "automatic_reversal_decision": False},
        {"invoice_id_negative": "N1", "invoice_id_positive": "P2",
         "relation_review_category": "Relación financiera múltiple ambigua",
         "relation_review_rationale": "N1 tiene dos contrapartes.",
         "stock_jaccard": 0.0, "description_jaccard": 0.0,
         "degree_negative": 2, "degree_positive": 1,
         "multiple_counterparty_flag": True, "automatic_reversal_decision": False},
    ])
    result = enrich_dossiers_with_relations(dossiers, relations).set_index("InvoiceNo")
    assert bool(result.loc["N1", "has_multiple_counterparties"]) is True
    assert bool(result.loc["P1", "has_multiple_counterparties"]) is False
    assert bool(result.loc["P2", "has_multiple_counterparties"]) is False


def test_invoice_kpi_contributions_reconcile_additive_metrics():
    from src.kpi_calculation import invoice_kpi_contributions

    lines = pd.DataFrame({
        "InvoiceNo": ["A", "A", "CB"], "CustomerID": [1, 1, 2],
        "Revenue": [10.0, 5.0, -3.0], "Quantity": [2, 1, -1],
        "UnitPrice": [5.0, 5.0, 3.0],
    })
    result = invoice_kpi_contributions(lines)
    assert result.invoice_records.sum() == len(lines)
    assert result.invoice_recorded_revenue.sum() == pytest.approx(lines.Revenue.sum())
    assert result.invoice_quantity_sum.sum() == pytest.approx(lines.Quantity.sum())
    assert result.invoice_cancellation_lines.sum() == 1


def test_kpi_sensitivity_is_hypothetical_and_does_not_mutate_source():
    from src.kpi_calculation import kpi_sensitivity

    lines = pd.DataFrame({
        "InvoiceNo": ["A", "A", "B"], "CustomerID": [1, 1, 2],
        "Revenue": [10.0, 5.0, 20.0], "Quantity": [2, 1, 4],
        "UnitPrice": [5.0, 5.0, 5.0],
    })
    original = lines.copy(deep=True)
    scores = pd.DataFrame({"InvoiceNo": ["A", "B"], "if_flag": [1, 0]})
    result = kpi_sensitivity(lines, scores, "if_flag", "IF_test")
    revenue = result.set_index("kpi").loc["recorded_revenue"]
    assert revenue.observed_all_records == pytest.approx(35.0)
    assert revenue.hypothetical_after_exclusion == pytest.approx(20.0)
    assert "hipotético" in revenue.interpretation
    pd.testing.assert_frame_equal(lines, original)


def test_kpi_sensitivity_rejects_duplicate_invoice_scores():
    from src.kpi_calculation import kpi_sensitivity

    lines = pd.DataFrame({
        "InvoiceNo": ["A"], "CustomerID": [1], "Revenue": [10.0],
        "Quantity": [1], "UnitPrice": [10.0],
    })
    scores = pd.DataFrame({"InvoiceNo": ["A", "A"], "if_flag": [1, 0]})
    with pytest.raises(ValueError, match="fila única"):
        kpi_sensitivity(lines, scores, "if_flag")
