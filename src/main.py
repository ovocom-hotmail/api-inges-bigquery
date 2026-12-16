"""Punto de entrada: extracción e ingesta independientes."""

import argparse
import json
import logging
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

from src.api_client import ApiClient
from src.bq_loader import BigQueryLoader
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


def extract_data() -> bool:
    """Consulta la API y genera CSV. No necesita conexión con BigQuery."""
    logging.info("Iniciando extracción API")
    config_path = "src/config.json"
    cfg = load_config(config_path)
    fecha_ini, fecha_fin = get_date_range(cfg)
    if not fecha_ini or not fecha_fin:
        logging.info("Ejecución de extracción saltada: no hay rango válido.")
        return True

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

    # Se conserva la regla original: avanzar si flujos fue exitoso,
    # incluso cuando la respuesta válida no contiene registros.
    if ok_flujos:
        new_start = (
            datetime.strptime(fecha_fin, "%Y%m%d %H:%M:%S")
            + timedelta(seconds=1)
        ).strftime("%Y%m%d %H:%M:%S")
        cfg["start_date"] = new_start
        save_config(cfg, config_path)
        logging.info("start_date actualizado en %s -> %s", config_path, new_start)
    else:
        logging.warning("No se actualizó start_date por error en flujos")

    logging.info(
        "Extracción completada: rango=%s -> %s, estructura=%s (%s), flujos=%s (%s)",
        fecha_ini, fecha_fin, n_estructura, "OK" if ok_estructura else "ERROR",
        n_flujos, "OK" if ok_flujos else "ERROR",
    )
    return ok_estructura and ok_flujos


def ingest_data() -> bool:
    """Procesa los CSV pendientes, sin depender de la API ni de sus claves."""
    logging.info("Iniciando ingesta BigQuery")
    files = sorted(Path("data").glob("*.csv"))
    if not files:
        logging.info("No hay CSV pendientes en data/")
        return True

    with open("src/config.json", encoding="utf-8") as stream:
        cfg = json.load(stream)

    tables = {
        "estructura": cfg["landing_estructura"],
        "flujos": cfg["landing_flujos"],
    }
    loader = BigQueryLoader(cfg)
    total_ok = 0
    total_failed = 0
    for csv_file in files:
        source = csv_file.name.split("_", 1)[0]
        if source not in tables:
            logging.warning("CSV no reconocido; se conserva: %s", csv_file)
            total_failed += 1
            continue
        if loader.ingest_csv_file(csv_file, tables[source], source, "respaldo"):
            total_ok += 1
        else:
            total_failed += 1

    logging.info("Ingesta terminada: correctos=%d; errores=%d", total_ok, total_failed)
    return total_failed == 0


def run() -> int:
    setup_logging()
    parser = argparse.ArgumentParser(description="Extracción API e ingesta BigQuery")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--all", action="store_true", help="Ejecuta ambos procesos (predeterminado)")
    group.add_argument("--extract", action="store_true", help="Solo extracción API a CSV")
    group.add_argument("--ingest", action="store_true", help="Solo ingesta CSV a BigQuery")
    args = parser.parse_args()

    failed = False
    if not args.ingest:
        try:
            failed = not extract_data() or failed
        except Exception:
            failed = True
            logging.exception("La extracción falló")

    if not args.extract:
        try:
            failed = not ingest_data() or failed
        except Exception:
            failed = True
            logging.exception("La ingesta falló")

    logging.info("Programa finalizado, errores=%s", failed)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(run())
