# API Inges BigQuery

Proceso de extracción de datos desde API REST autenticada mediante Token Bearer, con control incremental por fechas, exportación a CSV y actualización automática del punto de continuidad de carga.

---

# Arquitectura

```text
┌─────────────────┐
│  config.json    │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Obtener Token   │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Calcular rango  │
│ de fechas       │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ API Estructura  │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Exportar CSV    │
└─────────────────┘

         │

         ▼

┌─────────────────────────┐
│ API ValoresFlujo...     │
└────────────┬────────────┘
             │
             ▼
┌─────────────────────────┐
│ Exportar CSV            │
└────────────┬────────────┘
             │
             ▼
┌─────────────────────────┐
│ Actualizar start_date   │
└─────────────────────────┘
```

---

# Requisitos

## Sistema Operativo

- Ubuntu 22.04 o superior
- WSL2 Ubuntu (Windows)
- Linux compatible

## Python

Versión recomendada:

```bash
Python 3.10+
```

Verificar versión:

```bash
python3 --version
```

---

# Dependencias

## Librerías del sistema

Actualizar repositorios:

```bash
sudo apt update
```

Instalar Python y soporte para entornos virtuales:

```bash
sudo apt install python3 python3-pip python3-venv -y
```

---

## Librerías Python

Instalar mediante:

```bash
pip install requests pandas
```

o

```bash
pip install -r requirements.txt
```

---

# Instalación

## Clonar repositorio

```bash
git clone <url-del-repositorio>
```

Entrar al proyecto:

```bash
cd api-inges-bigquery
```

---

## Crear entorno virtual

Crear entorno:

```bash
python3 -m venv .venv
```

Activar entorno:

```bash
source .venv/bin/activate
```

Verificar:

```bash
which python

python --version
```

Debería mostrar:

```text
.../api-inges-bigquery/.venv/bin/python
```

---

## Instalar dependencias

```bash
pip install -r requirements.txt
```

Si no existe requirements.txt:

```bash
pip install requests pandas
```

---

# Estructura del Proyecto

```text
api-inges-bigquery/
│
├── src/
│   ├── main.py
│   ├── exporters.py
│   ├── config.json
│   └── ...
│
├── data/
│
├── logs/
│
├── requirements.txt
│
├── README.md
│
└── .gitignore
```

---

# Configuración

Archivo:

```text
src/config.json
```

Ejemplo:

```json
{
  "api_url": "https://servidor-api",
  "auth_user": "usuario",
  "auth_pass": "password",
  "timeout": 60,
  "start_date": "20261201 00:00:00",
  "max_hours": 24,
  "lag_hours": 1,
  "default_mall": "MALL01"
}
```

---

# Parámetros

| Parámetro | Descripción |
|------------|-------------|
| api_url | URL base de la API |
| auth_user | Usuario de autenticación |
| auth_pass | Contraseña |
| timeout | Tiempo máximo de espera |
| start_date | Fecha inicial de procesamiento |
| max_hours | Ventana máxima de extracción |
| lag_hours | Horas de retraso para evitar datos incompletos |
| default_mall | Identificador de sucursal o mall |

---

# Ejecución

Desde la raíz del proyecto:

```bash
python3 -m src.main
```

o

```bash
python -m src.main
```

---

# Logs

Ubicación:

```text
logs/app.log
```

Visualizar últimas líneas:

```bash
tail -50 logs/app.log
```

Seguir log en tiempo real:

```bash
tail -f logs/app.log
```

---

# Archivos Generados

## Datos

```text
data/estructura_YYYYMMDDHHMM.csv
data/flujos_YYYYMMDDHHMM.csv
```

## Logs

```text
logs/app.log
```

---

# Comandos Git Útiles

## Ver estado

```bash
git status
```

## Ver cambios

```bash
git diff
```

## Agregar cambios

```bash
git add .
```

## Crear commit

```bash
git commit -m "Descripción del cambio"
```

## Subir cambios

```bash
git push
```

---

# Crear Nuevo Proyecto Basado en Este

Copiar proyecto:

```bash
cp -r api-inges-bigquery api-inges-bigquery-v2
```

Entrar:

```bash
cd api-inges-bigquery-v2
```

Eliminar historial Git:

```bash
rm -rf .git
```

Inicializar nuevo repositorio:

```bash
git init
```

Crear primer commit:

```bash
git add .
git commit -m "Proyecto inicial"
```

---

# Actualizar Dependencias

Generar requirements.txt:

```bash
pip freeze > requirements.txt
```

Instalar dependencias desde requirements:

```bash
pip install -r requirements.txt
```

---

# Solución de Problemas

## No encuentra pandas

Error:

```text
ModuleNotFoundError: No module named 'pandas'
```

Solución:

```bash
source .venv/bin/activate
pip install pandas
```

---

## Entorno administrado externamente

Error:

```text
externally-managed-environment
```

Solución:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

---

# Buenas Prácticas

- No subir credenciales al repositorio.
- Mantener actualizado `requirements.txt`.
- Ejecutar siempre dentro del entorno virtual.
- Mantener `logs/` y `data/` excluidos mediante `.gitignore`.
- Validar cambios en ambiente de prueba antes de desplegar.

---

# Autor

Proyecto de extracción incremental desde API REST hacia archivos CSV para procesos de integración y análisis de datos.
