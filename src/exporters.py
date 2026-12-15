import logging
import os
from datetime import datetime
from typing import Any

import pandas as pd


def save_to_csv(data: list[dict[str, Any]] | None, prefix: str, output_dir: str = "data") -> tuple[bool, int]:
    if data is None:
        logging.error(f"No se pudo guardar {prefix} porque hubo error sistémico en la consulta.")
        return False, 0

    if not data:
        logging.warning(f"No hay datos para {prefix}, no se genera CSV.")
        return True, 0

    os.makedirs(output_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d%H%M")
    filename = os.path.join(output_dir, f"{prefix}_{timestamp}.csv")

    try:
        df = pd.DataFrame(data)
        df.to_csv(filename, index=False)
        logging.info(f"Datos exportados a {filename} ({len(df)} registros)")
        return True, len(df)
    except Exception as e:
        logging.error(f"Error al guardar {prefix}: {e}", exc_info=True)
        return False, 0