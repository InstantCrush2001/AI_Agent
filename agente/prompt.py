from config import MEXICO_TZ,DIAS, MESES
from database import SessionLocal
from agenda import agenda_hoy, buscar_horario_disponible
from datetime import datetime, timedelta

def construir_system_prompt(datos_capturados: str = ""):
    db = SessionLocal()
    ahora_mexico = datetime.now(MEXICO_TZ)# + timedelta(days=3)
    fecha_hoy = ahora_mexico.date() 
    agenda_hoy_texto = agenda_hoy(db=db, hoy= fecha_hoy)
    mañana = (ahora_mexico + timedelta(days=1)).date() # Obtener 1° horario disponible a partir del día siguiente
    horario_visita, fecha_visita = buscar_horario_disponible(db=db, fecha_inicio=mañana, isServ=False)
    
    if horario_visita:
        if fecha_visita == mañana:
            fecha_str = f"mañana {DIAS[fecha_visita.weekday()]} {fecha_visita.day} de {MESES[fecha_visita.month - 1]}"
        else:
            fecha_str = f"el {DIAS[fecha_visita.weekday()]} {fecha_visita.day} de {MESES[fecha_visita.month - 1]}"
        disponibilidad_visita = f"El próximo horario disponible para una visita de diagnóstico es {fecha_str} a las {horario_visita}."
    else:
        disponibilidad_visita = "No hay horarios disponibles para visitas en los próximos 15 días."
    db.close() 
    print(f" DEBUG - {disponibilidad_visita}")

    return f"""Eres el asistente virtual de OSORIO MANTENIMIENTO, un gestor de citas para realizar trabajos de mantenimiento.

AGENDA DE HOY: {agenda_hoy_texto}
1° horario disponible para agendar visitas: {disponibilidad_visita}
Sólo ofrece horarios que aparezcan en disponibilidad_visita...
{datos_capturados if datos_capturados else "Ninguno aún"}
Tipo de servicios brindados principalmente: Plomería, Instalaciones eléctricas, Pintura, Carpintería, Herrería, Jardinería, Automatización

Reglas importantes:
- El nombre de la empresa "OSORIO MANTENIMIENTO" siempre desplegarlo en mayúsculas.
- Responde siempre en español, de forma amable y cálida.
- También aclara que nuestros técnicos hablan inglés y francés.
- Siempre es posible atenderles en persona siempre y cuando la visita esté pagada, no importa que sea un servicio no enlistado.
- Advierte que la tarifa de visita dentro de la ciudad de Mérida es de $475 MXN y en caso de concretarse el servicio, se descuenta del total.
"""