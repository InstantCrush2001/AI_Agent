import os
from zoneinfo import ZoneInfo
from dotenv import load_dotenv

load_dotenv()

MEXICO_TZ = ZoneInfo("America/Mexico_City")
DEBUG = os.environ.get("DEBUG", "false").lower() == "true"
MAX_MENSAJES = 30       # máximo de mensajes
VENTANA_MINUTOS = 60    # en una hora
ADMIN_NUMERO = os.environ.get("ADMIN_NUMERO", "")
NUMERO_ADMIN_CORTO = ADMIN_NUMERO.replace("whatsapp:+521", "")
PRECIO_VISITA = float(os.environ.get("PRECIO_VISITA", "475"))
MP_ACCESS_TOKEN = os.environ.get("MP_ACCESS_TOKEN")
META_VERIFY_TOKEN = os.environ.get("META_VERIFY_TOKEN")
META_ACCESS_TOKEN = os.environ.get("META_ACCESS_TOKEN")
META_PHONE_NUMBER_ID = os.environ.get("META_PHONE_NUMBER_ID")

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
