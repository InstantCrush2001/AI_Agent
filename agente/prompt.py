"""Arma el system prompt del agente a partir de prompt.md.

El texto vive en prompt.md; aquí solo se insertan los datos que cambian.
Ojo: si escribes llaves { } literales en prompt.md, duplícalas: {{ }}.
"""

from datetime import datetime
from pathlib import Path

from config import MEXICO_TZ, DIAS, MESES, NUMERO_ADMIN_CORTO, PRECIO_VISITA

PLANTILLA = (Path(__file__).parent / "prompt.md").read_text(encoding="utf-8")


def construir_system_prompt() -> str:
    hoy = datetime.now(MEXICO_TZ)
    fecha_hoy = (
        f"{DIAS[hoy.weekday()]} {hoy.day} de {MESES[hoy.month - 1]} de {hoy.year} "
        f"({hoy.strftime('%Y-%m-%d')})"
    )
    return PLANTILLA.format(
        fecha_hoy=fecha_hoy,
        numero_admin=NUMERO_ADMIN_CORTO,
        precio_visita=f"{float(PRECIO_VISITA):g}",
    )