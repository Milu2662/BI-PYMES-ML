"""Crea un Excel sintético pequeño con la estructura de Online Retail II.

Incluye los casos límite del documento de continuidad: facturas normales,
perfiles repetidos, devoluciones, cancelaciones, importes opuestos, clientes
faltantes, productos coincidentes, relaciones ambiguas y códigos especiales.

Uso:
    python tools/make_synthetic_excel.py [--out data/synthetic/synthetic_retail.xlsx]
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

COLS = ["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country"]
PRODUCTS = [(f"2{i:04d}", f"PRODUCTO DE PRUEBA {i}", round(0.5 + (i % 17) * 0.75, 2)) for i in range(60)]


def build(seed: int = 7) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    rows = []
    t0 = pd.Timestamp("2010-01-04 09:00")
    inv = 600000
    # 1. Facturas normales
    for k in range(260):
        inv += 1
        cust = float(13000 + rng.integers(0, 120))
        when = t0 + pd.Timedelta(hours=int(k * 7))
        for _ in range(int(rng.integers(1, 12))):
            code, desc, price = PRODUCTS[int(rng.integers(0, len(PRODUCTS)))]
            rows.append([str(inv), code, desc, int(rng.integers(1, 30)), when, price, cust, "United Kingdom"])
    # 2. Perfiles repetidos (facturas idénticas en estructura)
    for k in range(25):
        inv += 1
        rows.append([str(inv), "20001", "PRODUCTO DE PRUEBA 1", 12, t0 + pd.Timedelta(days=k), 1.25, 14001.0, "France"])
    # 3. Cancelación exacta de una factura previa (línea y cliente coinciden)
    rows.append(["C600010", "20003", "PRODUCTO DE PRUEBA 3", -5, t0 + pd.Timedelta(days=3), 2.75, 13050.0, "United Kingdom"])
    rows.append(["600900", "20003", "PRODUCTO DE PRUEBA 3", 5, t0 + pd.Timedelta(days=2), 2.75, 13050.0, "United Kingdom"])
    # 4. Importes opuestos sin productos comunes (ajuste manual y su reverso)
    rows.append(["600901", "M", "Manual", 1, t0 + pd.Timedelta(days=10), 4500.0, 13060.0, "United Kingdom"])
    rows.append(["C600902", "M", "Manual", -1, t0 + pd.Timedelta(days=11), 4500.0, 13060.0, "United Kingdom"])
    # 5. Relación ambigua: una cancelación con dos contrapartes posibles
    for n in ("600903", "600904"):
        rows.append([n, "20005", "PRODUCTO DE PRUEBA 5", 10, t0 + pd.Timedelta(days=20), 4.25, 13070.0, "Germany"])
    rows.append(["C600905", "20005", "PRODUCTO DE PRUEBA 5", -10, t0 + pd.Timedelta(days=21), 4.25, 13070.0, "Germany"])
    # 6. Devolución parcial
    rows.append(["C600906", "20008", "PRODUCTO DE PRUEBA 8", -2, t0 + pd.Timedelta(days=22), 6.5, 13080.0, "Spain"])
    # 7. Clientes faltantes
    for k in range(15):
        inv += 1
        rows.append([str(inv), "20010", "PRODUCTO DE PRUEBA 10", 3, t0 + pd.Timedelta(days=30 + k), 8.0, np.nan, "United Kingdom"])
    # 8. Códigos especiales y extremos
    rows += [
        ["600950", "POST", "POSTAGE", 3, t0 + pd.Timedelta(days=40), 18.0, 12500.0, "Germany"],
        ["600951", "DOT", "DOTCOM POSTAGE", 1, t0 + pd.Timedelta(days=41), 950.0, np.nan, "United Kingdom"],
        ["600952", "AMAZONFEE", "AMAZON FEE", 1, t0 + pd.Timedelta(days=42), 12000.0, np.nan, "United Kingdom"],
        ["A600953", "B", "Adjust bad debt", 1, t0 + pd.Timedelta(days=43), -9000.0, np.nan, "United Kingdom"],
        ["600954", "20020", "PRODUCTO DE PRUEBA 20", 50000, t0 + pd.Timedelta(days=44), 0.9, 13099.0, "Netherlands"],
        ["600955", "20021", "PRODUCTO DE PRUEBA 21", 0, t0 + pd.Timedelta(days=45), 1.0, 13098.0, "Netherlands"],
    ]
    # 9. Línea duplicada exacta
    rows.append(rows[0].copy())
    df = pd.DataFrame(rows, columns=COLS)
    half = len(df) // 2
    return {"Year 2009-2010": df.iloc[:half], "Year 2010-2011": df.iloc[half:]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/synthetic/synthetic_retail.xlsx")
    args = ap.parse_args()
    out = Path(args.out); out.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(out) as w:
        for name, df in build().items():
            df.to_excel(w, sheet_name=name, index=False)
    total = sum(len(d) for d in build().values())
    print(f"Excel sintético: {out} ({total} líneas)")


if __name__ == "__main__":
    main()
