import logging
import os
from datetime import datetime

import pandas as pd


def dataframe_from_data(data):

    if data is None:
        return None

    return pd.DataFrame(data)


def save_to_csv(
    data,
    prefix,
    output_dir="data"
):

    if data is None:

        logging.error(
            f"No se pudo guardar "
            f"{prefix} porque hubo error "
            f"sistémico en la consulta."
        )

        return False, 0

    if not data:

        logging.warning(
            f"No hay datos para "
            f"{prefix}, no se genera CSV."
        )

        return True, 0

    os.makedirs(
        output_dir,
        exist_ok=True
    )

    timestamp = (
        datetime.now()
        .strftime("%Y%m%d%H%M")
    )

    filename = os.path.join(
        output_dir,
        f"{prefix}_{timestamp}.csv"
    )

    try:

        df = pd.DataFrame(data)

        df.to_csv(
            filename,
            index=False
        )

        logging.info(
            f"Datos exportados a "
            f"{filename} "
            f"({len(df)} registros)"
        )

        return True, len(df)

    except Exception as e:

        logging.error(
            f"Error al guardar "
            f"{prefix}: {e}",
            exc_info=True
        )

        return False, 0