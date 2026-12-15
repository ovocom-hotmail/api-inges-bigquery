import json
import logging
import os
from datetime import datetime, timedelta


def load_config(config_path: str = "src/config.json") -> dict:
    with open(config_path, "r", encoding="utf-8") as f:
        cfg = json.load(f)

    auth_user = os.getenv("API_AUTH_USER")
    auth_pass = os.getenv("API_AUTH_PASS")

    if not auth_user or not auth_pass:
        raise ValueError("Faltan las variables de entorno API_AUTH_USER y/o API_AUTH_PASS.")

    cfg["auth_user"] = auth_user
    cfg["auth_pass"] = auth_pass
    return cfg


def save_config(cfg: dict, config_path: str = "src/config.json") -> None:
    # Nunca persistir credenciales en config.json
    sanitized = {k: v for k, v in cfg.items() if k not in {"auth_user", "auth_pass"}}
    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(sanitized, f, indent=2, ensure_ascii=False)


def get_date_range(cfg: dict) -> tuple[str | None, str | None]:
    start_date_str = cfg["start_date"]
    max_hours = int(cfg["max_hours"])
    lag_hours = int(cfg["lag_hours"])

    fecha_ini = datetime.strptime(start_date_str, "%Y%m%d %H:%M:%S")
    now = datetime.now()
    limit = now - timedelta(hours=(lag_hours + max_hours))

    if fecha_ini > limit:
        logging.info("No se ejecuta: fecha inicio supera el límite permitido.")
        return None, None

    fecha_fin = fecha_ini + timedelta(hours=max_hours)
    max_fin = now - timedelta(hours=lag_hours)
    if fecha_fin > max_fin:
        fecha_fin = max_fin

    fecha_ini_str = fecha_ini.strftime("%Y%m%d %H:%M:%S")
    fecha_fin_str = fecha_fin.strftime("%Y%m%d %H:%M:%S")

    logging.info(f"Rango calculado: {fecha_ini_str} -> {fecha_fin_str}")
    return fecha_ini_str, fecha_fin_str