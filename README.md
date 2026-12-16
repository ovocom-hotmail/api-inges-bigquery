# API → CSV → BigQuery Landing

**Versión funcional:** `v1.0.0`  
**Repositorio:** [ovocom-hotmail/api-inges-bigquery](https://github.com/ovocom-hotmail/api-inges-bigquery)  
**Commit de referencia:** `d654cc1`  
**Lenguaje:** Python  
**Entorno de desarrollo probado:** Ubuntu/WSL, Visual Studio Code y entorno virtual `.venv`.

## 1. Descripción y alcance

Este proyecto extrae información de una API REST, guarda los resultados en archivos CSV locales y los ingesta posteriormente en tablas *landing* de Google BigQuery. La extracción y la ingesta son procesos **independientes**: si la API está indisponible, pueden cargarse CSV previamente descargados; si BigQuery está indisponible, la extracción puede continuar acumulando archivos pendientes.

La versión `v1.0.0` cubre:

- Obtención de token y consulta de los endpoints de **estructura** y **flujos**.
- Cálculo del rango incremental de extracción a partir de la configuración.
- Exportación de CSV a `data/`.
- Ingesta por lotes de CSV a BigQuery Landing.
- Validación de claves compuestas y detección de claves repetidas en cada archivo.
- Control de carga por contenido mediante SHA-256 y un identificador de trabajo BigQuery determinista.
- Registro local del estado de ingesta y traslado de archivos cargados a `respaldo/`.
- Registro de eventos y errores en `logs/app.log`.

> **Límite de alcance:** la deduplicación definitiva por clave de negocio en tablas finales (`tb_opn_estructura` y `tb_opn_flujos`) corresponde a una etapa posterior. La validación en landing registra claves repetidas, pero **no equivale** a deduplicación global entre archivos o cargas históricas. La solución actual presupone **una sola ejecución de ingesta a la vez**.

## 2. Arquitectura y responsabilidades

```text
                         EJECUCIÓN: src/main.py
                ┌────────────────────────────────┐
                │ --extract | --ingest | --all   │
                │ sin argumentos = --all         │
                └────────────────────────────────┘
                            │                │
             EXTRACCIÓN     │                │     INGESTA
                            v                v
                       API REST           data/*.csv
                            │                │
                      Token / JSON      Validación CSV
                            │                │
                         data/*.csv     SHA-256 + manifiesto
                                             │
                                          BigQuery
                                  sdi_estructura / sdi_flujos
                                             │
                                    Trabajo confirmado
                                             │
                                         respaldo/
```

**Reglas operativas:**

1. La extracción no necesita credenciales de BigQuery para generar CSV.
2. La ingesta no necesita conectarse a la API ni solicitar un token.
3. `--all` intenta ambos trabajos de forma independiente; un error de extracción no debe impedir el intento de ingesta.
4. El avance de `start_date` depende únicamente de la extracción de *flujos* exitosa, **no** del resultado de BigQuery.
5. Los archivos cuyo trabajo de carga no se haya confirmado permanecen en `data/`.
6. No debe ejecutarse `--ingest` simultáneamente desde dos terminales o equipos con acceso a los mismos archivos y manifiesto.

## 3. Requisitos previos

| Componente | Propósito | Comprobación |
|---|---|---|
| Ubuntu/Linux o Ubuntu sobre WSL | Ejecución y comandos de ejemplo | `uname -a` |
| Python 3 y `venv` | Ejecución aislada de dependencias | `python3 --version` |
| `pip` | Instalación de paquetes | `python3 -m pip --version` |
| Git | Control de versiones | `git --version` |
| Visual Studio Code (recomendado) | Edición y depuración | `code --version` |
| Google Cloud CLI (`gcloud`) | Autenticación inicial ADC | `gcloud --version` |
| Acceso al servicio API REST | Obtener token y consultar datos | Credenciales y conectividad autorizadas |
| Proyecto y dataset BigQuery con permisos | Ingestar datos en landing | Prueba de acceso al dataset |

**Versiones:** el proyecto se ha ejecutado en un entorno identificado como Python **3.14**. No se afirma compatibilidad universal con otras versiones: usar una versión para la que las dependencias del repositorio se instalen y se hayan probado. Verificar primero `requirements.txt`.

**Permisos de Google Cloud:** la identidad usada debe poder crear trabajos de carga y escribir en las tablas del dataset correspondiente. Consultar con el administrador si la autenticación funciona pero se recibe `403 PermissionDenied`.

## 4. Estructura del proyecto

```text
api-inges-bigquery/
├── src/
│   ├── main.py               # Punto de entrada y modos de ejecución
│   ├── api_client.py         # Autenticación y consulta de la API
│   ├── config_loader.py      # Configuración y rango incremental
│   ├── exporters.py          # Escritura de CSV
│   ├── bq_loader.py          # Validaciones, cargas BigQuery y respaldo
│   ├── validators.py         # Validaciones auxiliares, si existe en el checkout
│   └── config.json           # Configuración local; revisar antes de versionar
├── data/                     # CSV pendientes de ingestión, generados
├── respaldo/                 # CSV cargados y manifiesto local
│   └── ingestion_manifest.json
├── logs/
│   └── app.log
├── tests/                    # Pruebas automatizadas, si existen
├── requirements.txt          # Dependencias, si está incluido
├── .gitignore
└── README.md
```

> Algunas rutas son generadas durante la ejecución y pueden no existir tras clonar el repositorio. Se representan para describir el funcionamiento; el listado efectivo de archivos debe verificarse con `find src -maxdepth 2 -type f` y `ls -la`.

### Módulos principales

- **`src/main.py`:** define la CLI, ejecuta `extract_data()` y/o `ingest_data()` y deja registro de los resultados.
- **`src/api_client.py`:** obtiene el token y consume los endpoints `estructura` y `ValoresFlujoInsertadoLite`.
- **`src/config_loader.py`:** lee y persiste configuración y calcula fechas mediante `get_date_range()`.
- **`src/exporters.py`:** genera archivos como `estructura_YYYYMMDDHHMM.csv` y `flujos_YYYYMMDDHHMM.csv`.
- **`src/bq_loader.py`:** comprueba el CSV, calcula SHA-256, administra el manifiesto, ejecuta/consulta el trabajo BigQuery y mueve el archivo cuando la carga se confirma.

## 5. Descarga e instalación

### 5.1. Clonar el repositorio

```bash
git clone git@github.com:ovocom-hotmail/api-inges-bigquery.git
cd api-inges-bigquery
```

Se requiere acceso SSH configurado en GitHub. Si el repositorio ya existe, **no es necesario clonarlo otra vez**: basta con entrar en su directorio. Para restaurar exactamente la primera versión publicada en un entorno de prueba, puede usarse `git checkout v1.0.0` (esto deja HEAD desacoplado; para comenzar desarrollos posteriores se recomienda crear una rama).

### 5.2. Instalar Python / entorno virtual (Ubuntu)

Si Python o `venv` no están instalados:

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git
```

En la raíz del proyecto:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

Se debe ver `(.venv)` al comienzo del prompt. En VS Code, abrir la carpeta con `code .` y seleccionar el intérprete `.venv/bin/python` desde **Python: Select Interpreter**.

### 5.3. Instalar bibliotecas

Si el repositorio incluye `requirements.txt`, tomarlo como fuente principal:

```bash
python -m pip install -r requirements.txt
```

En la implementación descrita intervienen los paquetes Python `google-cloud-bigquery` y `google-auth` (más las dependencias realmente importadas por los módulos de la API, según el repositorio). Si `requirements.txt` no existe o está incompleto, **revisar los imports reales** antes de instalar paquetes adicionales; no asumir versiones ni sustituir un archivo de dependencias existente.

Verificaciones:

```bash
python -m pip check
python -m compileall -q src
python -m src.main --help
```

## 6. Configuración de la aplicación

El programa usa el archivo `src/config.json`. Debe contener los parámetros exigidos por `ApiClient`, `config_loader` y `BigQueryLoader`. Los campos observados en el flujo de integración incluyen (las claves adicionales de la API y de cálculo de fechas deben cotejarse con el código real):

| Campo | Uso |
|---|---|
| `auth_user` | Usuario enviado en el cuerpo a la API |
| `default_mall` | Centro comercial o parámetro MALL por defecto |
| `start_date` | Inicio incremental de la extracción |
| `landing_estructura` | Nombre de tabla landing de estructura |
| `landing_flujos` | Nombre de tabla landing de flujos |
| `gcp_project_id` | Proyecto de Google Cloud |
| `bq_dataset` | Dataset de BigQuery |
| `bq_location` | Ubicación de BigQuery, opcional si se descubre desde el dataset |

Configuración referencial de las tablas (sin credenciales):

```json
{
  "gcp_project_id": "tc-sc-bi-bigdata-dp-opn-prod",
  "bq_dataset": "Technical_Tests",
  "landing_estructura": "sdi_estructura",
  "landing_flujos": "sdi_flujos"
}
```

**Este JSON es solo un fragmento ilustrativo, no debe reemplazar tu configuración real.** `ApiClient` y `get_date_range()` necesitan parámetros adicionales, incluidas las opciones de endpoint/token y el rango temporal. No se incluyen valores de contraseñas, tokens ni URLs privadas.

La fecha incremental utiliza el formato `YYYYMMDD HH:MM:SS` (por ejemplo, `20261205 00:00:05`). El archivo `config.json` puede cambiar durante la extracción. **Antes de hacer un commit**, revisarlo y eliminar datos sensibles; idealmente versionar una plantilla sin credenciales y gestionar la configuración efectiva fuera de Git.

## 7. Autenticación de Google BigQuery (ADC)

Para pruebas en un entorno local, utilizar las credenciales de aplicación de Google (*Application Default Credentials*, ADC):

```bash
gcloud config set project tc-sc-bi-bigdata-dp-opn-prod
gcloud auth application-default login
```

Si estás en Ubuntu/WSL y el navegador no se abre:

```bash
gcloud auth application-default login --no-launch-browser
```

Completa el acceso en el navegador y pega el código solicitado **solo en tu terminal**. No publiques códigos de autorización, tokens ni el archivo local de credenciales.

Para esta autenticación por usuario, si existe una variable que apunta a credenciales antiguas/no válidas, revisarla y, si procede, desactivarla antes de iniciar sesión:

```bash
unset GOOGLE_APPLICATION_CREDENTIALS
```

Comprobar que Python encuentra ADC:

```bash
python -c "import google.auth; c, p = google.auth.default(); print('ADC OK:', type(c).__name__)"
```

Comprobar acceso de lectura al dataset sin modificarlo:

```bash
python - <<'PY'
from google.cloud import bigquery
client = bigquery.Client(project='tc-sc-bi-bigdata-dp-opn-prod')
dataset = client.get_dataset('tc-sc-bi-bigdata-dp-opn-prod.Technical_Tests')
print('BIGQUERY OK:', dataset.dataset_id, dataset.location)
PY
```

**Nota WSL/Windows:** si se usa `gcloud` instalado en Windows desde Ubuntu, el archivo ADC puede quedar en un directorio distinto del esperado por Python de Linux. Comprobar la ubicación de la configuración y evitar copiar credenciales al repositorio.

Documentación oficial: [Configurar ADC para desarrollo local](https://cloud.google.com/docs/authentication/set-up-adc-local-dev-environment) y [Carga de archivos locales en BigQuery](https://cloud.google.com/bigquery/docs/loading-data-local).

## 8. Ejecución

**Todas las órdenes deben ejecutarse desde la carpeta raíz** del repositorio, con `.venv` activo.

| Comando | Efecto |
|---|---|
| `python -m src.main` | Extrae y después ingesta; modo predeterminado |
| `python -m src.main --all` | Equivalente al anterior |
| `python -m src.main --extract` | Solo API → CSV |
| `python -m src.main --ingest` | Solo CSV pendientes → BigQuery → respaldo |
| `python -m src.main --help` | Muestra los argumentos |

### 8.1. Extracción (`--extract`)

1. Lee `src/config.json`.
2. Calcula `fecha_ini` y `fecha_fin`.
3. Obtiene token y consulta ambos endpoints.
4. Escribe los CSV en `data/`.
5. Avanza `start_date` si la exportación de flujos fue satisfactoria; si no hay un rango válido, registra que se omite esa ejecución.

**Importante:** conservar la regla actual de avance por flujos es una decisión de esta versión. Estructura y flujos no comparten una transacción atómica en el origen.

### 8.2. Ingesta (`--ingest`)

1. Busca `data/*.csv`.
2. Reconoce el prefijo `estructura_` o `flujos_`.
3. Valida cabeceras, claves no vacías y cantidad de registros.
4. Calcula SHA-256 y consulta el estado registrado en `respaldo/ingestion_manifest.json` y/o el job BigQuery.
5. Carga mediante un trabajo CSV en la tabla landing correspondiente.
6. Verifica el resultado del trabajo.
7. Al confirmar éxito, actualiza el manifiesto y traslada el CSV a `respaldo/`.
8. Si no obtiene confirmación o el CSV es inválido, registra el error y conserva el archivo pendiente.

La carga usa el comportamiento `WRITE_APPEND` en landing. El control por SHA-256 identifica **contenido de archivo**, no sustituye la unicidad por claves de negocio; la reconciliación de jobs es importante ante interrupciones intermedias.

### 8.3. Ejecución completa (`--all`)

```bash
python -m src.main
```

Primero intenta extracción y después ingesta, manteniendo independientes los errores de cada etapa. **Las ejecuciones `--all` y `--ingest` pueden realizar cargas reales** y generar costes/permisos asociados a BigQuery; confirmar el proyecto de destino antes de ejecutarlas.

## 9. Tablas y claves de negocio

**Entorno de BigQuery usado en la prueba:**

- Proyecto: `tc-sc-bi-bigdata-dp-opn-prod`
- Dataset: `Technical_Tests`
- Landing de estructura: `sdi_estructura`
- Landing de flujos: `sdi_flujos`

| Entidad | Clave compuesta | Tratamiento |
|---|---|---|
| Estructura | `IDSENSOR + PERIMETRO + IDZONA` | Maestro; las claves se pueden repetir entre extracciones sin constituir necesariamente un error |
| Flujos | `ID + TIMESTAMP_INICIO + TIMESTAMP_FIN` | Transaccional; misma clave implica duplicado, **no** corrección |

La tabla de estructura final debe mantener una fila por clave y actualizar atributos únicamente si cambian. La tabla final de flujos debe conservar una sola transacción por clave. **Esta lógica final aún no está implementada en la versión `v1.0.0`.**

BigQuery permite declarar clave primaria, pero **no la impone automáticamente**: la unicidad debe controlarse en el procesamiento. Ver [restricciones de claves en BigQuery](https://cloud.google.com/bigquery/docs/primary-foreign-keys).

### Validaciones realizadas en la primera entrega

Se analizaron cuatro CSV de cada entidad:

| Indicador | Estructura | Flujos |
|---|---:|---:|
| Archivos | 4 | 4 |
| Registros examinados | 504 | 118.302 |
| Claves distintas | 126 | 118.302 |
| Ocurrencias de clave repetida | 378 | 0 |

Los resultados confirman el patrón esperado en **esa muestra**, no garantizan la ausencia de duplicados en futuras extracciones o en cargas históricas. En la prueba de integración se observaron registros en ambas tablas landing.

## 10. Logs, control de carga y respaldo

**Log principal:**

```bash
tail -100 logs/app.log
```

El logging actual guarda mensajes en archivo, por lo que una ejecución puede finalizar sin mostrar mensajes en la terminal.

**Archivos pendientes:**

```bash
find data -maxdepth 1 -type f -name '*.csv' | sort
```

**Archivos respaldados:**

```bash
find respaldo -maxdepth 1 -type f -name '*.csv' | sort
```

**Manifest de ingesta:** `respaldo/ingestion_manifest.json`. Contiene, según la implementación, archivo, destino, SHA-256, número de filas, duplicados internos detectados, `job_id`, ubicación, estado y marca de actualización.

No borrar ni editar manualmente el manifiesto o los CSV para resolver reintentos sin comprobar primero el estado del trabajo en BigQuery. Mantener una política externa de copia de seguridad para `respaldo/` y su manifiesto, pues están excluidos de Git.

## 11. Verificación y diagnóstico

| Síntoma | Comprobación inicial | Acción sugerida |
|---|---|---|
| `DefaultCredentialsError` | `python -c "import google.auth; google.auth.default()"` | Completar `gcloud auth application-default login` en el mismo entorno de Python |
| `403 PermissionDenied` o acceso denegado | Proyecto, dataset e identidad ADC | Solicitar permisos apropiados al administrador de GCP |
| Salida vacía en terminal | `tail -100 logs/app.log` | Revisar mensajes del logger |
| Sin rango válido | `start_date` y parámetros de fechas utilizados en `get_date_range()` | Revisar ventana temporal, sin modificar fechas a ciegas |
| Un CSV no es procesado | Prefijo, cabecera y claves requeridas | Corregir origen o revisar error sin alterar archivos ya cargados |
| CSV permanece en `data/` | Log, manifiesto y `job_id` | Verificar el estado real del trabajo antes de reintentar |
| Archivo de respaldo ya existe | Nombre y SHA-256 | No sobrescribir; revisar colisión de nombre/contenido |
| Varias cargas simultáneas | Procesos Python activos | Detener concurrencia antes de reintentar |

Pruebas inocuas sugeridas:

```bash
python -m compileall -q src
python -m src.main --help
python -m pip check
git status
```

**No equivale** a una prueba integral de API, permisos y BigQuery; para ello se requiere una ejecución controlada.

## 12. Git, GitHub y seguridad

Versión oficial inicial:

- Tag: `v1.0.0`
- Commit: `d654cc1`
- Rama publicada: `main`

Verificar el estado del repositorio:

```bash
git status
git log --oneline -5
git tag -l
git remote -v
```

### Reglas de exclusión recomendadas (`.gitignore`)

```gitignore
.venv/
venv/
__pycache__/
*.pyc
.pytest_cache/
data/
respaldo/
logs/
.env
.env.*
credentials/
*.key
```

No añadir a Git archivos de credenciales, tokens, datos extraídos, respaldos, logs ni el manifiesto. **Ojo:** `.gitignore` no deja de rastrear automáticamente un archivo que ya está versionado. Comprobar con `git ls-files` los archivos sensibles que pudieran estar rastreados. Para `src/config.json`, revisar y retirar secretos antes de publicarlo; es recomendable mantener una plantilla segura en el repositorio y la configuración privada fuera de él.

Para incorporar cambios de documentación después de la etiqueta inicial:

```bash
git add README.md
git diff --cached -- README.md
git commit -m "docs: documenta instalacion y operacion de v1.0.0"
git push origin main
```

Esta actualización de README es un **commit posterior**; no cambia el contenido ya etiquetado de `v1.0.0` salvo que se gestione una nueva versión explícitamente.

## 13. Limitaciones conocidas y próximos pasos

- **Concurrencia:** el manifiesto local no es un mecanismo de bloqueo distribuido; ejecutar una sola ingesta a la vez.
- **Dependencia del manifiesto y del historial de jobs:** para operación a mayor escala, conviene un control durable y centralizado y una política de restauración.
- **Landing vs finales:** faltan transformaciones y deduplicación global en `tb_opn_estructura` y `tb_opn_flujos`.
- **Esquemas CSV:** validar estabilidad de tipos, nombres de columnas, formatos de fechas y compatibilidad con esquemas BigQuery existentes.
- **Automatización pendiente:** pruebas unitarias, CI/CD, Docker, gestión de secretos, métricas y alertas.
- **Seguridad:** no enviar credenciales a GitHub y utilizar la identidad de GCP con los permisos mínimos necesarios.

## 14. Referencias técnicas

- [Python: entornos virtuales](https://docs.python.org/3/tutorial/venv.html)
- [Google Cloud: credenciales ADC locales](https://cloud.google.com/docs/authentication/set-up-adc-local-dev-environment)
- [BigQuery: cargar un archivo local](https://cloud.google.com/bigquery/docs/loading-data-local)
- [BigQuery: claves primarias y foráneas](https://cloud.google.com/bigquery/docs/primary-foreign-keys)
- [GitHub: ignorar archivos con `.gitignore`](https://docs.github.com/en/get-started/git-basics/ignoring-files)

---

**Nota de mantenimiento:** esta documentación se preparó a partir del comportamiento y código compartidos durante el desarrollo de `v1.0.0`. No se tuvo acceso directo a todo el contenido actual del repositorio ni a su `requirements.txt`/`config.json` completo en esta sesión. Antes de reutilizarla como especificación contractual, confirmar nombres de campos y dependencias con el checkout de Git correspondiente.
