# BI-PYMES-ML

Herramienta experimental de Business Intelligence para analizar información transaccional de ventas, evaluar la calidad de los datos, priorizar facturas atípicas y aportar evidencia para su revisión. El proyecto integra reglas de calidad, métodos no supervisados de detección de anomalías y análisis de sensibilidad de indicadores.

> **Estado actual:** el flujo analítico de extremo a extremo está implementado y validado sobre el conjunto Online Retail II. La ejecución se realiza desde línea de comandos mediante `run_pipeline.py`. La interfaz de escritorio para usuarios no técnicos aún no forma parte de esta versión.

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

La validación integral más reciente sobre el conjunto de referencia terminó correctamente con 13 etapas exitosas, 27 pruebas aprobadas y 53.628 facturas integradas. La huella SHA-256 del archivo de entrada permaneció sin cambios.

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
├── notebook/                # Exploración y experimentación
├── paper/                   # Material de investigación
├── results/
│   └── metrics/             # Resultados y auditorías generadas
├── scripts_*.py              # Etapas y auditorías del flujo
├── src/                     # Módulos reutilizables del análisis
├── tests/                   # Pruebas automatizadas
├── run_pipeline.py           # Ejecución integral
├── requirements.txt
└── README.md
```

## Limitaciones y trabajo futuro

La validación actual demuestra que el flujo puede ejecutarse de principio a fin sobre el dataset de referencia; no constituye una validación de desempeño en producción ni una prueba de generalización a cualquier PYME. La selección y ponderación definitiva de señales requiere validación adicional con datos y conocimiento del negocio. También está pendiente desarrollar y validar la interfaz de escritorio orientada a usuarios no técnicos.
