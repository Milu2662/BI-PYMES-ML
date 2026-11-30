"""Compara rankings compuestos con y sin MAD y ponderaciones alternativas."""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
METRICS = Path(__import__("os").environ.get("BI_PYMES_ML_METRICS", ROOT / "results/metrics"))


def main():
    data = pd.read_csv(METRICS / "invoice_anomaly_priority_ranking.csv")
    required = ["InvoiceNo", "Isolation Forest_percentile", "LOF_percentile", "MAD_percentile"]
    missing = set(required).difference(data.columns)
    if missing:
        raise ValueError(f"Faltan columnas: {sorted(missing)}")

    specs = {
        "IF_LOF_50_50": {"Isolation Forest_percentile": 0.5, "LOF_percentile": 0.5},
        "IF_LOF_MAD_EQUAL": {"Isolation Forest_percentile": 1/3, "LOF_percentile": 1/3, "MAD_percentile": 1/3},
        "IF_LOF_MAD_45_45_10": {"Isolation Forest_percentile": 0.45, "LOF_percentile": 0.45, "MAD_percentile": 0.10},
        "IF_LOF_MAD_40_40_20": {"Isolation Forest_percentile": 0.40, "LOF_percentile": 0.40, "MAD_percentile": 0.20},
    }
    for name, weights in specs.items():
        denom = sum(weights.values())
        data[name] = sum(data[col] * weight for col, weight in weights.items()) / denom
        data[name + "_rank"] = data[name].rank(method="first", ascending=False).astype(int)

    reference = data["IF_LOF_50_50"]
    summary = []
    for name in specs:
        ranks = data[name + "_rank"]
        row = {"ranking": name,
               "spearman_vs_IF_LOF": data[[name, "IF_LOF_50_50"]].corr(method="spearman").iloc[0,1]}
        for pct in [1, 3, 5, 10]:
            n = max(1, int(np.ceil(len(data) * pct / 100)))
            a = set(data.nsmallest(n, name + "_rank")["InvoiceNo"].astype(str))
            b = set(data.nsmallest(n, "IF_LOF_50_50_rank")["InvoiceNo"].astype(str))
            row[f"top{pct}_jaccard_vs_IF_LOF"] = len(a & b) / len(a | b)
        summary.append(row)

    summary_df = pd.DataFrame(summary)
    summary_df.to_csv(METRICS / "priority_weight_sensitivity.csv", index=False)
    cols = ["InvoiceNo"] + [name + "_rank" for name in specs]
    data[cols].to_csv(METRICS / "priority_weight_rankings.csv", index=False)
    print("Comparación de ponderaciones:")
    print(summary_df.to_string(index=False))
    print("\nTop 15 por ranking IF+LOF:")
    show = data.nsmallest(15, "IF_LOF_50_50_rank")
    print(show[["InvoiceNo"] + [name + "_rank" for name in specs]].to_string(index=False))
    print("\nArchivos generados: priority_weight_sensitivity.csv, priority_weight_rankings.csv")


if __name__ == "__main__":
    main()
