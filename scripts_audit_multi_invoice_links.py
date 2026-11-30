"""Auditoría de relaciones uno-a-varios y similitud completa de productos.

Los candidatos se mantienen como evidencia para revisión; no se confirman ni
se eliminan registros. La similitud se calcula con todos los renglones fuente.
"""
from pathlib import Path
import re
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
METRICS = Path(__import__("os").environ.get("BI_PYMES_ML_METRICS", ROOT / "results/metrics"))
RAW = Path(__import__("os").environ.get("BI_PYMES_ML_DATA", ROOT / "data/raw/online_retail_II.xlsx"))


def normalize_text(value):
    if pd.isna(value):
        return ""
    return re.sub(r"\s+", " ", str(value).strip().upper())


def invoice_product_sets(lines):
    data = lines.copy()
    data["invoice_id"] = data["InvoiceNo"].astype(str)
    data["stock_key"] = data["StockCode"].map(normalize_text)
    data["description_key"] = data["Description"].map(normalize_text)
    result = {}
    for invoice_id, group in data.groupby("invoice_id", sort=False):
        result[invoice_id] = {
            "stock": {x for x in group["stock_key"] if x},
            "description": {x for x in group["description_key"] if x},
        }
    return result


def similarity(a, b, key):
    left, right = a[key], b[key]
    intersection = left & right
    union = left | right
    return {
        f"{key}_intersection": len(intersection),
        f"{key}_jaccard": len(intersection) / len(union) if union else np.nan,
        f"{key}_containment_min": (
            len(intersection) / min(len(left), len(right))
            if left and right else np.nan
        ),
    }


def main():
    from src.preprocessing import load_retail_excel

    lines = load_retail_excel(str(RAW))
    sets = invoice_product_sets(lines)
    features = lines.assign(invoice_id=lines["InvoiceNo"].astype(str)).groupby(
        "invoice_id"
    ).agg(
        total_revenue=("Revenue", "sum"),
        invoice_date=("InvoiceDate", "min"),
        customer_count=("CustomerID", "nunique"),
        customer_id=("CustomerID", "first"),
        country=("Country", "first"),
        line_count=("InvoiceNo", "size"),
    ).reset_index().rename(columns={"invoice_id": "InvoiceNo"})
    feature_map = features.set_index("InvoiceNo").to_dict("index")

    amount = pd.read_csv(METRICS / "invoice_amount_link_evidence_audit.csv")
    exact = pd.read_csv(METRICS / "invoice_exact_reversal_candidates.csv")
    amount_keys = ["invoice_id_negative", "invoice_id_positive"]
    for key in amount_keys:
        amount[key] = amount[key].astype(str)
        exact[key] = exact[key].astype(str)
    exact_counts = exact.groupby(amount_keys).agg(
        exact_line_groups=("StockCode", "size"),
        exact_products=("StockCode", "nunique"),
        exact_abs_quantity=("abs_quantity", "sum"),
    ).reset_index()

    rows = []
    for _, row in amount.iterrows():
        neg, pos = str(row[amount_keys[0]]), str(row[amount_keys[1]])
        left, right = sets.get(neg), sets.get(pos)
        if left is None or right is None:
            continue
        sm = similarity(left, right, "stock")
        dm = similarity(left, right, "description")
        nf, pf = feature_map[neg], feature_map[pos]
        rows.append({
            **row.to_dict(),
            **sm,
            **dm,
            "negative_line_count": nf["line_count"],
            "positive_line_count": pf["line_count"],
            "negative_distinct_stock_codes": len(left["stock"]),
            "positive_distinct_stock_codes": len(right["stock"]),
            "negative_revenue_from_source": nf["total_revenue"],
            "positive_revenue_from_source": pf["total_revenue"],
            "revenue_pair_abs_difference": abs(
                abs(nf["total_revenue"]) - abs(pf["total_revenue"])
            ),
        })
    similarity_df = pd.DataFrame(rows).merge(
        exact_counts, on=amount_keys, how="left"
    )
    for col in ["exact_line_groups", "exact_products", "exact_abs_quantity"]:
        similarity_df[col] = similarity_df[col].fillna(0).astype(int)
    similarity_df["has_exact_line_evidence"] = similarity_df["exact_line_groups"].gt(0)
    similarity_df["product_overlap_flag"] = (
        similarity_df["stock_intersection"].gt(0)
        | similarity_df["description_intersection"].gt(0)
    )
    similarity_df.to_csv(METRICS / "invoice_link_product_similarity.csv", index=False)

    # Grado de cada factura en el grafo de coincidencias por importe.
    edges = amount[amount["amount_difference"].abs().le(0.01)].copy()
    adjacency = {}
    for _, row in edges.iterrows():
        a, b = str(row[amount_keys[0]]), str(row[amount_keys[1]])
        adjacency.setdefault(a, set()).add(b)
        adjacency.setdefault(b, set()).add(a)

    degree_rows = []
    for invoice_id, neighbors in adjacency.items():
        inv = feature_map.get(invoice_id, {})
        neighbor_values = [feature_map.get(n, {}).get("total_revenue", np.nan) for n in neighbors]
        neighbor_values = [v for v in neighbor_values if pd.notna(v)]
        own = inv.get("total_revenue", np.nan)
        degree_rows.append({
            "InvoiceNo": invoice_id,
            "amount_candidate_degree": len(neighbors),
            "counterparty_invoice_ids": " | ".join(sorted(neighbors)),
            "invoice_revenue": own,
            "counterparties_revenue_sum": float(np.sum(neighbor_values)),
            "net_revenue_with_all_counterparties": (
                own + float(np.sum(neighbor_values)) if pd.notna(own) else np.nan
            ),
            "absolute_amounts_sum": float(np.sum(np.abs(neighbor_values))),
        })
    degree = pd.DataFrame(degree_rows).sort_values(
        ["amount_candidate_degree", "InvoiceNo"], ascending=[False, True]
    )
    degree.to_csv(METRICS / "invoice_link_multi_counterparty_audit.csv", index=False)

    # Componentes conexas de pares financieros: identifica redes con >2 facturas.
    seen, components = set(), []
    for node in adjacency:
        if node in seen:
            continue
        stack, component = [node], set()
        while stack:
            current = stack.pop()
            if current in component:
                continue
            component.add(current)
            stack.extend(adjacency.get(current, set()) - component)
        seen |= component
        if len(component) > 2:
            records = [feature_map.get(x, {}) for x in component]
            revenues = [x.get("total_revenue", np.nan) for x in records]
            revenues = [v for v in revenues if pd.notna(v)]
            components.append({
                "invoice_count": len(component),
                "invoice_ids": " | ".join(sorted(component)),
                "sum_recorded_revenue": float(np.sum(revenues)),
                "sum_absolute_revenue": float(np.sum(np.abs(revenues))),
                "net_revenue_close_to_zero": (
                    abs(float(np.sum(revenues))) <= 0.01 if revenues else False
                ),
            })
    component_df = pd.DataFrame(components)
    if not component_df.empty:
        component_df = component_df.sort_values(
            ["invoice_count", "net_revenue_close_to_zero"],
            ascending=[False, False],
        )
    component_df.to_csv(METRICS / "invoice_link_candidate_components.csv", index=False)

    print(f"Facturas en fuente: {len(sets):,}")
    print(f"Pares financieros evaluados con similitud: {len(similarity_df):,}")
    print(f"Pares con coincidencia exacta de líneas: {int(similarity_df.has_exact_line_evidence.sum()):,}")
    print(f"Pares con al menos un producto coincidente: {int(similarity_df.product_overlap_flag.sum()):,}")
    print(f"Facturas con más de una contraparte: {int(degree.amount_candidate_degree.gt(1).sum()):,}")
    print(f"Componentes con más de dos facturas: {len(component_df):,}")
    print("\nFacturas con más contrapartes:")
    print(degree.head(20).to_string(index=False))
    print("\nComponentes de mayor tamaño:")
    print(component_df.head(20).to_string(index=False))
    print(f"\nArchivos generados en {METRICS}:")
    print("invoice_link_product_similarity.csv")
    print("invoice_link_multi_counterparty_audit.csv")
    print("invoice_link_candidate_components.csv")


if __name__ == "__main__":
    main()
