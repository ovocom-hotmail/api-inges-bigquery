import logging
from typing import Any

REQUIRED_FIELDS_BY_ENDPOINT: dict[str, set[str]] = {
    "estructura": set(),
    "ValoresFlujoInsertadoLite": set(),
}


def validate_token_payload(payload: Any) -> str:
    if isinstance(payload, str) and payload.strip():
        return payload.strip()
    if isinstance(payload, dict):
        for key in ("token", "access_token", "jwt"):
            val = payload.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
    raise ValueError(f"Estructura de token inválida: {type(payload).__name__}")


def validate_records_payload(endpoint: str, payload: Any) -> list[dict[str, Any]] | None:
    if payload is None:
        return []

    records: Any = payload
    if isinstance(payload, dict):
        for wrapper_key in ("data", "items", "results", "records"):
            if wrapper_key in payload:
                records = payload[wrapper_key]
                break

    if not isinstance(records, list):
        logging.error(
            f"Validación JSON fallida en '{endpoint}': se esperaba una lista, se recibió {type(records).__name__}."
        )
        return None

    required_fields = REQUIRED_FIELDS_BY_ENDPOINT.get(endpoint, set())
    validated: list[dict[str, Any]] = []

    for idx, item in enumerate(records):
        if not isinstance(item, dict):
            logging.error(
                f"Validación JSON fallida en '{endpoint}' índice {idx}: elemento no es objeto JSON ({type(item).__name__})."
            )
            return None
        missing = required_fields - set(item.keys())
        if missing:
            logging.error(
                f"Validación JSON fallida en '{endpoint}' índice {idx}: faltan campos {sorted(missing)}."
            )
            return None
        validated.append(item)

    return validated