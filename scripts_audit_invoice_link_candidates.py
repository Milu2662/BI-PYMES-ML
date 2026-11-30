"""Audita la evidencia contextual de candidatos por importe total.

No cambia los datos fuente ni confirma relaciones. Recalifica la prioridad según
proximidad temporal, cliente y semejanza de concepto.
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent
METRICS = Path(__import__("os").environ.get("BI_PYMES_ML_METRICS", ROOT / "results/metrics"))
SOURCE = METRICS / "invoice_amount_reversal_candidates.csv"


def main():
    pairs = pd.read_csv(SOURCE)
    pairs["abs_days"] = pairs["days_between"].abs()
    pairs["manual_negative"] = pairs["descriptions_negative"].fillna("").str.strip().str.casefold().eq("manual")
    pairs["manual_positive"] = pairs["descriptions_positive"].fillna("").str.strip().str.casefold().eq("manual")
    pairs["both_manual"] = pairs["manual_negative"] & pairs["manual_positive"]
    pairs["same_description"] = (
        pairs["descriptions_negative"].fillna("").str.strip().str.casefold()
        == pairs["descriptions_positive"].fillna("").str.strip().str.casefold()
    )
    pairs["same_stock_codes"] = (
        pairs["stock_codes_negative"].fillna("").str.strip()
        == pairs["stock_codes_positive"].fillna("").str.strip()
    )
    pairs["quantity_opposite"] = (
        pairs["quantity_sum_negative"].abs() == pairs["quantity_sum_positive"].abs()
    )
    pairs["within_one_hour"] = pairs["abs_days"] <= (1 / 24)
    pairs["within_one_day"] = pairs["abs_days"] <= 1

    pairs["evidence_tier"] = "Baja"
    strong = (
        pairs["same_customer"]
        & pairs["within_one_hour"]
        & (
            pairs["same_description"]
            | pairs["same_stock_codes"]
            | pairs["both_manual"]
        )
    )
    moderate = (
        pairs["same_customer"]
        & pairs["within_one_day"]
    ) | (
        pairs["customer_missing_on_either_side"]
        & pairs["within_one_hour"]
        & (pairs["same_description"] | pairs["both_manual"])
    )
    pairs.loc[moderate, "evidence_tier"] = "Media"
    pairs.loc[strong, "evidence_tier"] = "Alta"

    # Sensibilidad de la ventana, usando el universo de candidatos detectado.
    sensitivity = []
    for hours, label in [(1, "1 hora"), (6, "6 horas"), (24, "24 horas"),
                         (48, "48 horas"), (168, "7 días")]:
        subset = pairs[pairs["abs_days"] <= hours / 24]
        sensitivity.append({
            "time_window": label,
            "candidate_pairs": len(subset),
            "same_customer": int(subset["same_customer"].sum()),
            "customer_missing": int(subset["customer_missing_on_either_side"].sum()),
            "same_description": int(subset["same_description"].sum()),
            "both_manual": int(subset["both_manual"].sum()),
            "exact_amount": int(subset["amount_difference"].eq(0).sum()),
        })
    pd.DataFrame(sensitivity).to_csv(
        METRICS / "invoice_amount_link_window_sensitivity.csv", index=False
    )

    # Detalle enriquecido para revisar evidencia, sin diagnosticar vínculo.
    cols = [
        "invoice_id_negative", "invoice_id_positive", "days_between",
        "total_revenue_negative", "total_revenue_positive", "amount_difference",
        "customer_key_negative", "customer_key_positive", "same_customer",
        "customer_missing_on_either_side", "same_description", "same_stock_codes",
        "quantity_opposite", "both_manual", "evidence_tier",
        "descriptions_negative", "descriptions_positive",
    ]
    pairs.sort_values(
        ["evidence_tier", "abs_days"],
        ascending=[False, True],
    )[cols].to_csv(
        METRICS / "invoice_amount_link_evidence_audit.csv", index=False
    )

    print("Ventanas temporales:")
    print(pd.DataFrame(sensitivity).to_string(index=False))
    print("\nNiveles de evidencia:")
    print(pairs["evidence_tier"].value_counts().to_string())
    print("\nCoincidencias por importe sin evidencia contextual suficiente:")
    weak = pairs[pairs["evidence_tier"] == "Baja"]
    print(f"{len(weak):,} de {len(pairs):,}")
    print("\nEjemplos de candidatos débiles:")
    print(weak[cols].head(12).to_string(index=False))
    print("\nArchivos generados:")
    print(METRICS / "invoice_amount_link_window_sensitivity.csv")
    print(METRICS / "invoice_amount_link_evidence_audit.csv")


if __name__ == "__main__":
    main()
