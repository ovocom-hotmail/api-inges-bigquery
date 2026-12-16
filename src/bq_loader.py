"""Carga idempotente de CSV locales a tablas landing de BigQuery.

La deduplicación por clave de negocio se realizará después en tablas finales.
Esta implementación asume un único proceso de ingesta a la vez.
"""

import csv
import hashlib
import json
import logging
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path

from google.api_core.exceptions import Conflict, NotFound
from google.cloud import bigquery

KEY_FIELDS = {
    "estructura": ("IDSENSOR", "PERIMETRO", "IDZONA"),
    "flujos": ("ID", "TIMESTAMP_INICIO", "TIMESTAMP_FIN"),
}


class BigQueryLoader:
    def __init__(self, cfg: dict):
        self.project_id = cfg["gcp_project_id"]
        self.dataset = cfg["bq_dataset"]
        self.client = bigquery.Client(project=self.project_id)
        self._location = cfg.get("bq_location")

    def _table_id(self, table_name: str) -> str:
        if not table_name or not table_name.replace("_", "").isalnum():
            raise ValueError(f"Nombre de tabla inválido: {table_name!r}")
        return f"{self.project_id}.{self.dataset}.{table_name}"

    def _dataset_location(self) -> str:
        if not self._location:
            dataset = self.client.get_dataset(
                f"{self.project_id}.{self.dataset}"
            )
            self._location = dataset.location
        return self._location

    @staticmethod
    def _sha256(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    @staticmethod
    def _analyze_csv(path: Path, source_name: str) -> tuple[int, int]:
        """Valida cabecera y claves; cuenta filas y claves repetidas.

        Landing conserva registros duplicados: aquí solo se informa su cantidad.
        """
        if source_name not in KEY_FIELDS:
            raise ValueError(f"Origen sin claves configuradas: {source_name}")
        required = KEY_FIELDS[source_name]
        seen = set()
        duplicates = 0
        rows = 0
        with path.open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            headers = reader.fieldnames or []
            if len(headers) != len(set(headers)):
                raise ValueError(f"Columnas repetidas en {path.name}")
            missing = set(required).difference(headers)
            if missing:
                raise ValueError(f"Columnas obligatorias ausentes: {sorted(missing)}")
            for number, row in enumerate(reader, start=2):
                if None in row:
                    raise ValueError(f"CSV con columnas adicionales en línea {number}")
                key = tuple((row.get(col) or "").strip() for col in required)
                if any(not value for value in key):
                    raise ValueError(f"Clave incompleta en línea {number}: {required}")
                if key in seen:
                    duplicates += 1
                else:
                    seen.add(key)
                rows += 1
        if rows == 0:
            raise ValueError(f"CSV sin registros: {path.name}")
        return rows, duplicates

    @staticmethod
    def _read_manifest(path: Path) -> dict:
        if not path.exists():
            return {}
        with path.open("r", encoding="utf-8") as stream:
            data = json.load(stream)
        if not isinstance(data, dict):
            raise ValueError("El manifiesto de ingesta no es válido")
        return data

    @staticmethod
    def _write_manifest(path: Path, manifest: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_name(path.name + ".tmp")
        try:
            with temp.open("w", encoding="utf-8") as stream:
                json.dump(manifest, stream, indent=2, ensure_ascii=False)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp, path)
        finally:
            if temp.exists():
                temp.unlink()

    def ingest_csv_file(
        self,
        file_path: str | Path,
        table_name: str,
        source_name: str,
        backup_dir: str | Path = "respaldo",
    ) -> bool:
        """Carga una vez por contenido y tabla, y respalda tras confirmar el job.

        Si hay error, deja el CSV en data/ para reintentar.
        """
        src = Path(file_path)
        backup = Path(backup_dir)
        backup.mkdir(parents=True, exist_ok=True)
        manifest_path = backup / "ingestion_manifest.json"
        target = backup / src.name
        table_id = self._table_id(table_name)
        try:
            if not src.is_file():
                raise FileNotFoundError(src)
            size = src.stat().st_size
            sha = self._sha256(src)
            rows, duplicates = self._analyze_csv(src, source_name)
            logging.info(
                "Validación CSV: %s filas=%s claves_repetidas=%s",
                src.name, rows, duplicates
            )
            if duplicates:
                logging.warning(
                    "%s contiene %s claves repetidas; se conservan en landing",
                    src.name, duplicates
                )
            manifest = self._read_manifest(manifest_path)
            manifest_key = f"{table_id}:{sha}"
            entry = manifest.get(manifest_key, {})
            job_id = "landing_" + hashlib.sha256(
                manifest_key.encode("utf-8")
            ).hexdigest()[:48]
            if target.exists():
                if self._sha256(target) != sha:
                    raise FileExistsError(
                        f"El respaldo {target} existe con otro contenido; "
                        "no se sobrescribe"
                    )
            location = self._dataset_location()
            if entry.get("estado") == "CARGADO":
                logging.info("Contenido ya cargado: %s", src.name)
            else:
                manifest[manifest_key] = {
                    "archivo": src.name,
                    "tabla": table_id,
                    "sha256": sha,
                    "registros": rows,
                    "duplicados_en_archivo": duplicates,
                    "job_id": job_id,
                    "location": location,
                    "estado": "CARGANDO",
                    "actualizado_utc": datetime.now(timezone.utc).isoformat(),
                }
                self._write_manifest(manifest_path, manifest)
                try:
                    job = self.client.get_job(job_id, location=location)
                    logging.info("Reconciliando job existente %s", job_id)
                except NotFound:
                    job_cfg = bigquery.LoadJobConfig(
                        source_format=bigquery.SourceFormat.CSV,
                        skip_leading_rows=1,
                        autodetect=True,
                        write_disposition=bigquery.WriteDisposition.WRITE_APPEND,
                        create_disposition=bigquery.CreateDisposition.CREATE_IF_NEEDED,
                        max_bad_records=0,
                        allow_quoted_newlines=True,
                    )
                    try:
                        with src.open("rb") as stream:
                            job = self.client.load_table_from_file(
                                stream,
                                table_id,
                                job_id=job_id,
                                location=location,
                                job_config=job_cfg,
                                rewind=True,
                            )
                    except Conflict:
                        job = self.client.get_job(job_id, location=location)
                if str(job.destination) != table_id:
                    raise ValueError(
                        f"Job {job_id} apunta a {job.destination}, no a {table_id}"
                    )
                job.result()
                if job.error_result:
                    raise RuntimeError(f"Job fallido {job_id}: {job.error_result}")
                loaded = job.output_rows
                if loaded is not None and loaded != rows:
                    raise ValueError(
                        f"Conteo diferente para {src.name}: CSV={rows}, BigQuery={loaded}"
                    )
                manifest[manifest_key]["estado"] = "CARGADO"
                manifest[manifest_key]["actualizado_utc"] = (
                    datetime.now(timezone.utc).isoformat()
                )
                self._write_manifest(manifest_path, manifest)
                logging.info("Job BigQuery confirmado: %s filas=%s", job_id, loaded)
            if self._sha256(src) != sha or src.stat().st_size != size:
                raise RuntimeError("El CSV cambió durante la ingesta: no se moverá")
            if target.exists():
                # Mismo contenido ya respaldado; retirar el pendiente idéntico.
                src.unlink()
            else:
                shutil.move(str(src), str(target))
            logging.info("CSV respaldado: %s -> %s", src, target)
            return True
        except Exception:
            logging.exception("Error en ingesta de %s; permanece en data", src)
            return False
