# BI-PYMES-ML

Herramienta experimental de Business Intelligence para analizar información transaccional de ventas, evaluar la calidad de los datos, priorizar facturas atípicas y aportar evidencia para su revisión. El proyecto integra reglas de calidad, métodos no supervisados de detección de anomalías y análisis de sensibilidad de indicadores.

> **Estado actual:** el flujo analítico de extremo a extremo está implementado y validado sobre el conjunto Online Retail II. Se ejecuta desde línea de comandos con `run_pipeline.py` y los resultados del artículo se pueden explorar en un tablero web hecho con Streamlit (`streamlit run app.py`). La interfaz de escritorio para usuarios no técnicos sigue pendiente.

## Objetivo y alcance

BI-PYMES-ML busca convertir datos transaccionales en información útil para apoyar la revisión y la toma de decisiones. En su estado actual permite:

- Perfilar la calidad y consistencia de los datos de entrada.
- Construir características por factura a partir de las líneas transaccionales.
- Detectar facturas atípicas con Isolation Forest y Local Outlier Factor (LOF), y producir señales diagnósticas adicionales mediante MAD.
- Priorizar casos para revisión, conservando las señales de los detectores como evidencia y no como veredictos.
- Identificar posibles relaciones entre facturas mediante coincidencias de líneas, importes, productos y proximidad temporal.
- Generar expedientes de revisión con información de las facturas y sus transacciones de origen.
- Comparar indicadores observados con escenarios hipotéticos en los que se excluyen temporalmente facturas señaladas.

El alcance se limita al análisis de registros de ventas y facturas. **El sistema no calcula utilidad ni rentabilidad**, no reemplaza un sistema contable y no toma decisiones automáticas sobre transacciones.

## Dataset de referencia

Se utiliza **Online Retail II**, publicado por el repositorio UCI Machine Learning Repository:

- DOI: [10.24432/C5CG6D](https://doi.org/10.24432/C5CG6D).
- [Ficha del conjunto de datos](https://archive.ics.uci.edu/dataset/502/online+retail+ii).
- Archivo esperado por defecto: `data/raw/online_retail_II.xlsx`.

El conjunto corresponde a transacciones de un minorista del Reino Unido entre 2009 y 2011. No es una muestra representativa de las PYMES colombianas. Por tanto, los resultados permiten validar el funcionamiento técnico y explorar el método, pero no demostrar por sí solos su generalización a empresas colombianas o a otros sectores.

El flujo espera un archivo Excel compatible con la estructura de Online Retail II. El archivo de origen no se modifica.

## Arquitectura del flujo

La ejecución integral está coordinada por `run_pipeline.py`, que realiza una validación inicial del archivo y ejecuta las etapas en secuencia:

1. **Priorización experimental:** consolida señales de los detectores y construye rankings de revisión.
2. **Coincidencias exactas:** busca líneas de factura con referencias, cantidades e importes compatibles.
3. **Coincidencias financieras:** identifica facturas con importes opuestos dentro de ventanas temporales.
4. **Auditoría de candidatos:** evalúa la sensibilidad de las coincidencias a las ventanas de tiempo y revisa la evidencia.
5. **Relaciones entre múltiples facturas:** analiza solapamientos de productos y conexiones entre varias facturas.
6. **Evaluación de relaciones:** clasifica las relaciones candidatas según la evidencia disponible.
7. **Evidencia de revisión:** reúne señales relevantes para los casos priorizados.
8. **Expedientes de facturas:** genera dossiers individuales para facilitar la inspección.
9. **Auditoría de expedientes:** verifica la consistencia de los vínculos incluidos.
10. **Clasificación de evidencia:** asigna categorías explicables a las coincidencias encontradas.
11. **Enriquecimiento de expedientes:** incorpora la evidencia clasificada.
12. **Sensibilidad de ponderaciones:** compara alternativas de combinación de señales para la priorización.
13. **Auditoría integrada:** consolida calidad de datos, indicadores, facturas, relaciones y escenarios de sensibilidad.

El proceso se detiene si una etapa falla o si no se generan las salidas esperadas. Al finalizar, registra un manifiesto de ejecución con el estado de las etapas, tiempos, archivos generados y huella SHA-256 de la fuente.

## Requisitos

- macOS, Linux o Windows con Python compatible.
- Entorno virtual de Python.
- Dependencias declaradas en `requirements.txt`.
- Archivo Excel de entrada compatible con Online Retail II.

Instalación de dependencias:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

En Windows, la activación del entorno virtual se realiza con:

```powershell
.venv\Scripts\Activate.ps1
```

## Ejecución

Desde la raíz del repositorio:

```bash
.venv/bin/python run_pipeline.py
```

Por defecto, el programa busca el archivo:

```text
data/raw/online_retail_II.xlsx
```

Para indicar otro archivo Excel compatible:

```bash
.venv/bin/python run_pipeline.py --input /ruta/al/archivo.xlsx
```

En Windows, se puede ejecutar con:

```powershell
.venv\Scripts\python.exe run_pipeline.py
```

La ejecución completa sobre Online Retail II puede tardar varios minutos, dependiendo del equipo.

## Tablero de exploración (Streamlit)

El tablero muestra la calidad de los datos, las facturas marcadas por los tres detectores y la sensibilidad de los indicadores, con las cifras del artículo y con ejecuciones nuevas que el usuario configura.

```bash
pip install -r requirements.txt
streamlit run app.py
```

Se abre en `http://localhost:8501`. La primera vez procesa el Excel (menos de un minuto con Online Retail II) y guarda una copia de trabajo en `data/processed/`; las siguientes cargas son inmediatas.

| Página | Qué muestra |
|---|---|
| Inicio y datos | Archivo activo, huella SHA-256, carga de un Excel propio (se valida antes de usarlo) o descarga desde la UCI. |
| Resumen ejecutivo | Transacciones, facturas, clientes, cancelaciones, índice de calidad, facturas e ingreso por mes, composición de las facturas. |
| Calidad de los datos | Completitud, unicidad, validez, faltantes por columna, reglas cumplidas e incumplidas, aporte de cada dimensión al índice. |
| Análisis exploratorio | Series mensuales con filtros de periodo y país, distribución de ingresos, precios, clientes, países y cancelaciones. |
| Detección de anomalías | Resultados con la configuración del artículo y ejecución interactiva de IF, LOF o z modificado con parámetros ajustables. |
| Evaluación de modelos | Precisión, exhaustividad, F1, VP y FP oficiales frente al azar, y una evaluación nueva con otra semilla, separada de la oficial. |
| Sensibilidad de indicadores | Cambio de los siete indicadores al excluir, como escenario hipotético, las facturas de cada método. |
| Explorador de facturas | Ficha de cada factura: métodos que la marcan, percentiles por variable y líneas de origen. |
| Descargas | CSV y Excel de variables, facturas marcadas, reporte de calidad y tablas oficiales. |

Las cifras oficiales del artículo están en `src/official_results.py` y en `results/official/`. El tablero nunca las mezcla con las ejecuciones interactivas, que solo viven en la sesión. El tablero no elimina ni corrige registros.

Las capturas de pantalla de `assets/screenshots/` se tomaron del tablero en ejecución con `tools/capture_screenshots.py`.

## Reproducir las cifras del artículo

```bash
python scripts_reproduce_article_results.py
```

Lee el Excel, repite el cálculo con los mismos parámetros y semillas de los notebooks y compara 36 cifras con las del artículo. La salida queda en `results/reproduction/comparison_with_official.csv`. En la última ejecución (pandas 3.1, scikit-learn 1.9) coincidieron las 36.

## Prueba aislada con un Excel sintético

`run_pipeline.py` acepta `--output-dir`, que también se puede fijar con la variable de entorno `BI_PYMES_ML_METRICS`. Así se prueba el flujo sin tocar `results/metrics/`:

```bash
python tools/make_synthetic_excel.py
python run_pipeline.py --input data/synthetic/synthetic_retail.xlsx --output-dir results/synthetic_test/metrics
```

El Excel sintético incluye facturas normales, perfiles repetidos, devoluciones, cancelaciones exactas, importes opuestos, una cancelación con dos contrapartes posibles, clientes faltantes, códigos especiales, un pedido extremo y una línea duplicada. Las 13 etapas terminan y la huella del archivo no cambia. La prueba `tests/test_dashboard.py::test_pipeline_writes_only_to_output_dir` lo verifica en cada ejecución de pytest.

## Artículo

La carpeta `paper/` tiene el artículo en formato IEEE (plantilla de conferencia):

| Archivo | Contenido |
|---|---|
| `article_ieee.tex`, `.pdf`, `.docx` | Versión final en inglés: resultados de la ejecución completa del software (calidad, traslape de detectores, auditoría de relaciones y sensibilidad del ingreso registrado), evaluación sintética y tablero. |
| `articulo_ieee_es.tex`, `.pdf`, `.docx` | Versión anterior en español, basada en los notebooks (sensibilidad de siete indicadores sobre la muestra de 30.000 facturas). |
| `figures/es/`, `figures/en/` | Figuras en PDF y PNG; `make_figures.py` las regenera desde las cifras oficiales. |
| `figures/tikz/` | Fuente del diagrama de arquitectura. |

Para compilar: `pdflatex articulo_ieee_es.tex` dos veces dentro de `paper/` (o subir la carpeta a Overleaf). El Word se genera con `python tools/tex_to_docx.py paper/articulo_ieee_es.tex paper/articulo_ieee_es.docx es paper/figures/es`.

## Resultados

Los resultados de la ejecución se guardan en `results/metrics/`. Entre los principales archivos se encuentran:

| Archivo | Contenido |
|---|---|
| `pipeline_run_manifest.json` | Estado, duración, etapas, salidas y huella de la fuente. |
| `integrated_data_quality_and_kpis.json` | Indicadores observados y resumen de calidad. |
| `integrated_audit_summary.json` | Resumen de integridad y cobertura de la auditoría integrada. |
| `integrated_invoice_audit.csv` | Tabla consolidada de auditoría por factura. |
| `invoice_kpi_contributions.csv` | Contribución de cada factura a los indicadores. |
| `integrated_kpi_sensitivity.csv` | Comparación de indicadores bajo escenarios hipotéticos. |
| `invoice_relation_review_classified.csv` | Relaciones candidatas y clasificación de evidencia. |
| `invoice_link_evidence_classified.csv` | Evidencia clasificada de coincidencias entre facturas. |

Los archivos adicionales de auditoría y expedientes se generan también en el mismo directorio. Los resultados se regeneran al ejecutar el flujo; conserva una copia de los archivos que necesites antes de realizar otra ejecución.

## Validación técnica

Para ejecutar las pruebas automatizadas:

```bash
.venv/bin/python -m pytest -q
```

Para comprobar la sintaxis de los módulos y scripts:

```bash
.venv/bin/python -m compileall -q src run_pipeline.py scripts_*.py
```

La validación integral más reciente sobre el conjunto de referencia terminó correctamente con 13 etapas exitosas y 53.628 facturas integradas (1.267 pares de relaciones candidatos y 1.894 facturas con relaciones). La huella SHA-256 del archivo de entrada permaneció sin cambios. La suite tiene las 27 pruebas originales más las del tablero, la reproducción de cifras y el aislamiento de salidas.

## Interpretación responsable

Los resultados deben interpretarse como apoyo a la revisión, no como decisiones definitivas:

- **Una anomalía estadística no equivale a un error.** Una factura puede ser inusual y, aun así, corresponder a una operación legítima.
- **Una coincidencia entre facturas no confirma una reversión.** Los importes opuestos, la cercanía temporal o los productos compartidos son indicios que requieren contexto y revisión humana.
- **No hay reversión automática.** Las relaciones identificadas se presentan como candidatas; el sistema no confirma ni ejecuta anulaciones.
- **La sensibilidad de KPI es hipotética.** Excluir temporalmente facturas señaladas sirve para observar cuánto cambiarían los indicadores, pero no implica que deban eliminarse del conjunto.
- **Los datos originales se conservan.** El proceso lee el archivo de entrada y comprueba su huella SHA-256 antes y después de la ejecución. No corrige, elimina ni sobrescribe transacciones.
- **Ingresos registrados no equivalen a utilidad.** Los indicadores describen los registros transaccionales disponibles y no incorporan costos ni gastos.

## Estructura del repositorio

```text
BI-PYMES-ML/
├── data/
│   └── raw/                 # Datos de entrada
├── app.py                   # Tablero Streamlit (streamlit run app.py)
├── dashboard/
│   ├── common.py            # Utilidades compartidas por las páginas
│   └── views/               # Páginas del tablero
├── notebook/                # Exploración y experimentación
├── paper/                   # Artículo IEEE (español e inglés) y figuras
├── results/
│   └── metrics/             # Resultados y auditorías generadas
├── scripts_*.py              # Etapas y auditorías del flujo
├── src/                     # Módulos reutilizables del análisis
├── results/official/        # Cifras oficiales del artículo
├── assets/screenshots/      # Capturas reales del tablero
├── tools/                   # Capturas, Excel sintético y conversión a Word
├── tests/                   # Pruebas automatizadas
├── run_pipeline.py           # Ejecución integral
├── requirements.txt
└── README.md
```

## Limitaciones y trabajo futuro

La validación actual demuestra que el flujo puede ejecutarse de principio a fin sobre el dataset de referencia; no constituye una validación de desempeño en producción ni una prueba de generalización a cualquier PYME. La selección y ponderación definitiva de señales requiere validación adicional con datos y conocimiento del negocio. También está pendiente desarrollar y validar la interfaz de escritorio orientada a usuarios no técnicos; el tablero Streamlit es una herramienta de exploración para la entrega académica y no se evaluó con usuarios de PYMES.
