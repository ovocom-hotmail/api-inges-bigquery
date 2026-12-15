import logging
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src.validators import validate_records_payload, validate_token_payload


class ApiClient:
    def __init__(self, cfg: dict):
        self.base_url = cfg["api_url"].rstrip("/")
        self.auth = (cfg["auth_user"], cfg["auth_pass"])
        self.timeout = cfg.get("timeout", 30)
        self.verify_ssl = bool(cfg.get("verify_ssl", False))

        retry_strategy = Retry(
            total=int(cfg.get("max_retries", 3)),
            backoff_factor=float(cfg.get("backoff_factor", 1.0)),
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["POST"],
            raise_on_status=False,
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)

        self.session = requests.Session()
        self.session.mount("https://", adapter)
        self.session.mount("http://", adapter)

        if not self.verify_ssl:
            requests.packages.urllib3.disable_warnings(
                requests.packages.urllib3.exceptions.InsecureRequestWarning
            )

    def get_token(self) -> str:
        url = f"{self.base_url}/api/token"
        try:
            response = self.session.post(
                url,
                auth=self.auth,
                verify=self.verify_ssl,
                timeout=10,
            )
            response.raise_for_status()
            token = validate_token_payload(response.json())
            logging.info("Token obtenido y validado correctamente.")
            return token
        except Exception as e:
            logging.error(f"Error al obtener token: {e}", exc_info=True)
            raise

    def fetch_data(self, endpoint: str, token: str, body: dict[str, Any]) -> list[dict[str, Any]] | None:
        url = f"{self.base_url}/api/{endpoint}"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        try:
            response = self.session.post(
                url,
                headers=headers,
                json=body,
                verify=self.verify_ssl,
                timeout=self.timeout,
            )
            response.raise_for_status()
            raw_data = response.json()
            data = validate_records_payload(endpoint, raw_data)

            if data is None:
                return None
            if not data:
                logging.warning(
                    f"Sin datos en {endpoint} para rango {body['FECHA_INI']} -> {body['FECHA_FIN']}"
                )
            else:
                logging.info(f"Datos obtenidos de {endpoint}, registros: {len(data)}")

            return data
        except requests.exceptions.Timeout:
            logging.error(f"Timeout al consultar {endpoint}", exc_info=True)
            return None
        except requests.exceptions.RequestException as e:
            logging.error(f"Error HTTP en {endpoint}: {e}", exc_info=True)
            return None
        except ValueError as e:
            logging.error(f"Respuesta JSON malformada en {endpoint}: {e}", exc_info=True)
            return None
        except Exception as e:
            logging.error(f"Error inesperado en {endpoint}: {e}", exc_info=True)
            return None