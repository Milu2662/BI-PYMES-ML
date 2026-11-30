"""Arma la figura del tablero para el artículo a partir de las capturas reales.

Cada panel se recorta en un límite natural de la página (después de una fila
completa de gráficos), sin la barra lateral, para que ningún gráfico quede cortado.

Uso:
    python tools/make_dashboard_figure.py
Salida: paper/figures/es/fig_tablero.png y paper/figures/en/fig_tablero.png
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "assets" / "screenshots"
SCALE = 2880 / 700  # las coordenadas de abajo se midieron sobre una vista de 700 px de ancho
X0, X1 = 172, 672
PANELS = [  # (archivo, y inicial, y final aproximada) en la vista de 700 px
    ("01_resumen_ejecutivo.png", 22, 343),
    ("04_deteccion_anomalias.png", 22, 364),
    ("05_evaluacion_modelos.png", 22, 366),
    ("06_sensibilidad_indicadores.png", 22, 371),
]
LETTERS = ["(a)", "(b)", "(c)", "(d)"]


def blank_row(im, y_guess, x0, x1, search=60):
    """Busca la fila blanca más cercana para no cortar texto ni gráficos."""
    a = np.asarray(im.convert("L"))[:, x0:x1]
    for d in range(search):
        for y in (y_guess + d, y_guess - d):
            if 0 <= y < a.shape[0] and a[y].min() > 245:
                return y
    return y_guess


def crop(name, y0, y1):
    im = Image.open(SHOTS / name).convert("RGB")
    x0, x1 = int(X0 * SCALE), int(X1 * SCALE)
    top = blank_row(im, int(y0 * SCALE), x0, x1)
    bot = blank_row(im, int(y1 * SCALE), x0, x1)
    return im.crop((x0, top, x1, bot))


def font(size):
    for f in ("/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf", "DejaVuSerif.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            continue
    return ImageFont.load_default()


def main():
    tiles = [crop(*p) for p in PANELS]
    w = max(t.width for t in tiles)
    gap, lab_h, border = 40, 90, 3
    rows = [tiles[0:2], tiles[2:4]]
    row_h = [max(t.height for t in r) for r in rows]
    W = 2 * (w + 2 * border) + gap
    H = sum(row_h) + 2 * (lab_h + 2 * border) + gap
    out = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(out)
    f = font(64)
    y = 0
    k = 0
    for r, rh in zip(rows, row_h):
        x = 0
        for t in r:
            d.rectangle([x, y, x + w + 2 * border - 1, y + t.height + 2 * border - 1], outline="#9a9a9a", width=border)
            out.paste(t, (x + border, y + border))
            tx = x + (w + 2 * border) // 2
            d.text((tx, y + rh + 2 * border + 18), LETTERS[k], fill="black", font=f, anchor="mt")
            x += w + 2 * border + gap
            k += 1
        y += rh + 2 * border + lab_h + gap
    out = out.crop((0, 0, W, y - gap))
    for lang in ("es", "en"):
        out.save(ROOT / "paper" / "figures" / lang / "fig_tablero.png", optimize=True)
    print("fig_tablero.png", out.size)


if __name__ == "__main__":
    main()
