"""Toma capturas reales del tablero en ejecución.

Uso (con el tablero corriendo en http://localhost:8501):
    python tools/capture_screenshots.py [--url http://localhost:8501] [--out assets/screenshots]
Requiere: pip install playwright && playwright install chromium
"""
import argparse
import os
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

PAGES = [
    ("Inicio y datos", "00_inicio_datos"),
    ("Resumen ejecutivo", "01_resumen_ejecutivo"),
    ("Calidad de los datos", "02_calidad_datos"),
    ("Análisis exploratorio", "03_analisis_exploratorio"),
    ("Detección de anomalías", "04_deteccion_anomalias"),
    ("Evaluación de modelos", "05_evaluacion_modelos"),
    ("Sensibilidad de indicadores", "06_sensibilidad_indicadores"),
    ("Explorador de facturas", "07_explorador_facturas"),
    ("Descargas", "08_descargas"),
]


def wait_idle(page, timeout=240):
    """Espera a que Streamlit termine de ejecutar el script de la página."""
    t0 = time.time()
    time.sleep(1.5)
    while time.time() - t0 < timeout:
        running = page.locator('[data-testid="stStatusWidget"]').count()
        spinners = page.locator('[data-testid="stSpinner"]').count()
        if running == 0 and spinners == 0:
            time.sleep(2.5)
            if page.locator('[data-testid="stStatusWidget"]').count() == 0:
                return
        time.sleep(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8501")
    ap.add_argument("--out", default="assets/screenshots")
    ap.add_argument("--width", type=int, default=1440)
    args = ap.parse_args()
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        exe = os.environ.get("CHROMIUM_PATH")
        browser = p.chromium.launch(executable_path=exe) if exe else p.chromium.launch()
        page = browser.new_page(viewport={"width": args.width, "height": 900}, device_scale_factor=2)
        page.goto(args.url)
        wait_idle(page)
        for title, name in PAGES:
            page.get_by_role("link", name=title).first.click()
            wait_idle(page)
            exc = page.locator('[data-testid="stException"]').count()
            # Streamlit desplaza el contenido dentro de stMain: se agranda la ventana para capturarlo completo.
            h = page.evaluate('document.querySelector(\'[data-testid="stMain"]\').scrollHeight')
            page.set_viewport_size({"width": args.width, "height": int(h) + 20})
            time.sleep(4)
            page.screenshot(path=str(out / f"{name}.png"), full_page=True)
            page.set_viewport_size({"width": args.width, "height": 900})
            print(f"{name}: {'ERROR en la página' if exc else 'ok'}")
        browser.close()


if __name__ == "__main__":
    main()
