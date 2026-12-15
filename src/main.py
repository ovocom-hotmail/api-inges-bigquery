import logging
import os
from datetime import datetime, timedelta

from src.api_client import ApiClient
from src.config_loader import get_date_range, load_config, save_config
from src.exporters import save_to_csv


def setup_logging(log_dir: str = "logs", log_file: str = "logs/app.log") -> None:
    os.makedirs(log_dir, exist_ok=True)
    logging.basicConfig(
        filename=log_file,
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        force=True,
    )


def run() -> None:
    setup_logging()
    config_path = "src/config.json"
    cfg = load_config(config_path)

    fecha_ini, fecha_fin = get_date_range(cfg)
    if not fecha_ini or not fecha_fin:
        logging.info("Ejecución saltada: no hay rango válido.")
        return

    client = ApiClient(cfg)
    token = client.get_token()

    body = {
        "USUARIO": cfg["auth_user"],
        "MALL": cfg["default_mall"],
        "FECHA_INI": fecha_ini,
        "FECHA_FIN": fecha_fin,
    }

    estructura = client.fetch_data("estructura", token, body)
    ok_estructura, n_estructura = save_to_csv(estructura, "estructura")

    flujos = client.fetch_data("ValoresFlujoInsertadoLite", token, body)
    ok_flujos, n_flujos = save_to_csv(flujos, "flujos")

    if ok_flujos:
        new_start = (
            datetime.strptime(fecha_fin, "%Y%m%d %H:%M:%S") + timedelta(seconds=1)
        ).strftime("%Y%m%d %H:%M:%S")
        cfg["start_date"] = new_start
        save_config(cfg, config_path)
        logging.info(f"start_date actualizado en {config_path} -> {new_start}")
    else:
        logging.warning("No se actualizó start_date porque hubo error sistémico en flujos.")

    logging.info(
        f"Ejecución completada: rango={fecha_ini} -> {fecha_fin}, "
        f"estructura={n_estructura} registros ({'OK' if ok_estructura else 'ERROR'}), "
        f"flujos={n_flujos} registros ({'OK' if ok_flujos else 'ERROR'})"
    )


if __name__ == "__main__":
    run()