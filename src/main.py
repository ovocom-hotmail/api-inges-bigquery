import requests
import pandas as pd
import logging
from datetime import datetime, timedelta
import json
import os

# --- Configuración de logging ---
os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    filename="logs/app.log",
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
# --- Cargar configuración ---
with open("src/config.json") as f:
    CONFIG = json.load(f)

BASE_URL = CONFIG["api_url"]
AUTH = (CONFIG["auth_user"], CONFIG["auth_pass"])
TIMEOUT = CONFIG["timeout"]

# --- Cargar configuración ---
def get_date_range(config_path="src/config.json"):
    with open(config_path, "r") as f:
        cfg = json.load(f)

    start_date_str = cfg["start_date"]
    max_hours = cfg["max_hours"]
    lag_hours = cfg["lag_hours"]

    # Parsear fecha inicio
    fecha_ini = datetime.strptime(start_date_str, "%Y%m%d %H:%M:%S")
    # Calcular límite superior (hora actual - (lag + max))
    now = datetime.now()
    limit = now - timedelta(hours=(lag_hours + max_hours))

    if fecha_ini > limit:
        logging.info("No se ejecuta: fecha inicio supera el límite permitido.")
        return None, None, cfg

    # Calcular fecha fin = fecha_ini + max_hours
    fecha_fin = fecha_ini + timedelta(hours=max_hours)

    # Ajustar fecha fin si excede (hora actual - lag)
    max_fin = now - timedelta(hours=lag_hours)
    if fecha_fin > max_fin:
        fecha_fin = max_fin

    # Formatear fechas
    fecha_ini_str = fecha_ini.strftime("%Y%m%d %H:%M:%S")
    fecha_fin_str = fecha_fin.strftime("%Y%m%d %H:%M:%S")

    logging.info(f"Rango calculado: {fecha_ini_str} → {fecha_fin_str}")
    return fecha_ini_str, fecha_fin_str, cfg

# Actuliza fecha inicial
def save_to_csv(data, prefix):
    if not data:
        logging.warning(f"No hay datos para {prefix}, no se genera CSV")
        return False
    os.makedirs("data", exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d%H%M")
    filename = f"data/{prefix}_{timestamp}.csv"
    try:
        df = pd.DataFrame(data)
        df.to_csv(filename, index=False)
        logging.info(f"Datos exportados a {filename}")
        return True
    except Exception as e:
        logging.error(f"Error al guardar {prefix}: {e}")
        return False

# --- 1. Obtener Token ---
def get_token():
    try:
        url = f"{BASE_URL}/api/token"
        response = requests.post(url, auth=AUTH, verify=False, timeout=10)
        response.raise_for_status()
        token = response.json()
        logging.info("Token obtenido correctamente")
        return token
    except Exception as e:
        logging.error(f"Error al obtener token: {e}")
        raise

# --- 2. Consumir datos genéricos ---
def fetch_data(endpoint, token, body):
    try:
        url = f"{BASE_URL}/api/{endpoint}"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        response = requests.post(url, headers=headers, json=body, timeout=TIMEOUT)
        response.raise_for_status()
        data = response.json()

        if not data:
            logging.warning(f"Sin datos en {endpoint} para rango {body['FECHA_INI']} → {body['FECHA_FIN']}")
        else:
            logging.info(f"Datos obtenidos de {endpoint}, registros: {len(data)}")

        return data
    except requests.exceptions.Timeout:
        logging.error(f"Timeout al consultar {endpoint}", exc_info=True)
        return None
    except requests.exceptions.RequestException as e:
        logging.error(f"Error HTTP en {endpoint}: {e}", exc_info=True)
        return None
    except Exception as e:
        logging.error(f"Error inesperado en {endpoint}: {e}", exc_info=True)
        return None


# --- 3. Guardar en CSV con timestamp ---
def save_to_csv(data, prefix):
    if data is None:  # error sistémico
        logging.error(f"No se pudo guardar {prefix} porque hubo error sistémico en la consulta")
        return False, 0
    if not data:  # sin datos
        logging.warning(f"No hay datos para {prefix}, no se genera CSV")
        return True, 0  # se considera ejecución válida aunque sin registros

    os.makedirs("data", exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d%H%M")
    filename = f"data/{prefix}_{timestamp}.csv"
    try:
        df = pd.DataFrame(data)
        df.to_csv(filename, index=False)
        logging.info(f"Datos exportados a {filename} ({len(df)} registros)")
        return True, len(df)
    except Exception as e:
        logging.error(f"Error al guardar {prefix}: {e}", exc_info=True)
        return False, 0


# --- Ejecución ---
if __name__ == "__main__":
    token = get_token()
    fecha_ini, fecha_fin, CONFIG = get_date_range()

    if fecha_ini and fecha_fin:
        body = {
            "USUARIO": CONFIG["auth_user"],
            "MALL": CONFIG["default_mall"],
            "FECHA_INI": fecha_ini,
            "FECHA_FIN": fecha_fin
        }

        estructura = fetch_data("estructura", token, body)
        ok_estructura, n_estructura = save_to_csv(estructura, "estructura")

        flujos = fetch_data("ValoresFlujoInsertadoLite", token, body)
        ok_flujos, n_flujos = save_to_csv(flujos, "flujos")

        # 👉 Solo actualizar config.json si flujos fue exitoso (no error sistémico)
        if ok_flujos:
            new_start = (datetime.strptime(fecha_fin, "%Y%m%d %H:%M:%S") + timedelta(seconds=1)).strftime("%Y%m%d %H:%M:%S")
            CONFIG["start_date"] = new_start
            with open("src/config.json", "w") as f:
                json.dump(CONFIG, f, indent=2)
            logging.info(f"start_date actualizado en config.json → {new_start}")
        else:
            logging.warning("No se actualizó start_date porque hubo error sistémico en flujos")

        # --- Resumen final ---
        logging.info(
            f"Ejecución completada: rango={fecha_ini} → {fecha_fin}, "
            f"estructura={n_estructura} registros ({'OK' if ok_estructura else 'ERROR'}), "
            f"flujos={n_flujos} registros ({'OK' if ok_flujos else 'ERROR'})"
        )
    else:
        logging.info("Ejecución saltada: no hay rango válido.")

