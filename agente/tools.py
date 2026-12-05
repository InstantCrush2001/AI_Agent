from datetime import datetime, timedelta
from config import MEXICO_TZ, DEBUG, PRECIO_VISITA, DIAS, MESES
from database import Visitas, CitaServicio, Cotizacion
from agenda import buscar_horario_disponible
from pagos.pagosMP import crear_link_pago

TOOLS = [
    {
        "name": "consultar_disponibilidad",
        "description": (
            "Busca el primer horario libre para una visita de diagnóstico a partir de una fecha. "
            "Úsala siempre antes de ofrecer un horario al cliente; nunca inventes horarios. "
            "Si el cliente no menciona una fecha, no envíes fecha_desde y se buscará desde mañana. "
            "Las visitas se agendan a partir del día siguiente; los domingos no se labora."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "fecha_desde": {
                    "type": "string",
                    "description": "Fecha desde la cual buscar, en formato YYYY-MM-DD.",
                },
            },
            "required": [],
        },
    },
    {
        "name": "consultar_citas_cliente",
        "description": (
            "Consulta las visitas, servicios y cotizaciones activas del cliente con el que estás hablando. "
            "Úsala antes de ofrecer una visita nueva (un cliente no puede tener dos visitas pendientes) "
            "y cuando el cliente pregunte por su cita, su pago o su cotización."
        ),
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "agendar_visita",
        "description": (
            "Registra una visita de diagnóstico y devuelve el link de pago. "
            "Úsala SOLO cuando el cliente ya confirmó que quiere la visita y ya te dio su nombre, "
            "la dirección (dentro de Mérida) y el tipo de servicio, y aceptó la fecha y hora que obtuviste "
            "con consultar_disponibilidad. Comparte el link de pago tal como lo recibas."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "nombre": {"type": "string", "description": "Nombre del cliente."},
                "direccion": {"type": "string", "description": "Dirección completa de la visita en Mérida."},
                "descripcion": {
                    "type": "string",
                    "description": "Tipo de servicio en pocas palabras, por ejemplo: plomería, jardinería.",
                },
                "fecha": {"type": "string", "description": "Fecha de la visita, formato YYYY-MM-DD."},
                "hora": {"type": "string", "description": "Hora de la visita, formato HH:MM (24 horas)."},
            },
            "required": ["nombre", "direccion", "descripcion", "fecha", "hora"],
        },
    },
]

def _hoy():
    return datetime.now(MEXICO_TZ).date()


def _fecha_legible(fecha):
    return f"{DIAS[fecha.weekday()]} {fecha.day} de {MESES[fecha.month - 1]}"


def _leer_fecha(texto):
    """Convierte 'YYYY-MM-DD' en fecha. Devuelve None si el formato es inválido."""
    try:
        return datetime.strptime(texto, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def consultar_disponibilidad(db, fecha_desde=None):
    manana = _hoy() + timedelta(days=1)
    desde = _leer_fecha(fecha_desde) if fecha_desde else manana
    if desde is None:
        return {"error": "Fecha inválida. Usa el formato YYYY-MM-DD."}
    if desde < manana:
        desde = manana  # las visitas se agendan a partir de mañana

    hora, fecha = buscar_horario_disponible(db=db, fecha_inicio=desde, isServ=False)
    if not hora:
        return {"disponible": False, "mensaje": "No hay horarios disponibles en los próximos 15 días."}

    return {
        "disponible": True,
        "fecha": str(fecha),
        "fecha_legible": _fecha_legible(fecha),
        "hora": hora,
    }


def consultar_citas_cliente(db, numero):
    hoy = _hoy()

    visitas = db.query(Visitas).filter(
        Visitas.numero == numero,
        Visitas.estado.in_(["pago pendiente", "pagado"]),
        Visitas.fecha_visita >= hoy,
    ).all()

    servicios = db.query(CitaServicio).filter(
        CitaServicio.numero == numero,
        CitaServicio.estado.in_(["pago pendiente", "pagado"]),
        CitaServicio.fecha_servicio >= hoy,
    ).all()

    cotizaciones = db.query(Cotizacion).filter(
        Cotizacion.numero == numero,
        Cotizacion.estado.in_(["enviada", "aceptada"]),
    ).all()

    return {
        "visitas": [
            {
                "fecha": str(v.fecha_visita),
                "hora": v.hora_visita.strftime("%H:%M") if v.hora_visita else None,
                "servicio": v.descripcion,
                "estado": v.estado,
            }
            for v in visitas
        ],
        "servicios": [
            {
                "fecha": str(s.fecha_servicio),
                "hora": s.hora_servicio.strftime("%H:%M") if s.hora_servicio else None,
                "trabajo": s.descripcion,
                "precio": s.precio,
                "estado": s.estado,
            }
            for s in servicios
        ],
        "cotizaciones": [
            {"trabajo": c.descripcion, "precio": c.precio, "estado": c.estado}
            for c in cotizaciones
        ],
    }


def agendar_visita(db, numero, nombre, direccion, descripcion, fecha, hora):
    # 1. Validar formato
    fecha_visita = _leer_fecha(fecha)
    if fecha_visita is None:
        return {"error": "Fecha inválida. Usa el formato YYYY-MM-DD."}
    try:
        hora_visita = datetime.strptime(hora, "%H:%M").time()
    except (TypeError, ValueError):
        return {"error": "Hora inválida. Usa el formato HH:MM."}

    if fecha_visita <= _hoy():
        return {"error": "Las visitas se agendan a partir de mañana."}

    # 2. Un cliente no puede tener dos visitas pendientes
    pendiente = db.query(Visitas).filter(
        Visitas.numero == numero,
        Visitas.estado.in_(["pago pendiente", "pagado"]),
        Visitas.fecha_visita >= _hoy(),
    ).first()
    if pendiente:
        return {
            "error": "El cliente ya tiene una visita programada.",
            "visita_existente": {
                "fecha": str(pendiente.fecha_visita),
                "hora": pendiente.hora_visita.strftime("%H:%M") if pendiente.hora_visita else None,
            },
        }

    # 3. Verificar que el horario siga libre (es el primero disponible de ese día)
    hora_libre, fecha_libre = buscar_horario_disponible(db=db, fecha_inicio=fecha_visita, isServ=False)
    if fecha_libre != fecha_visita or hora_libre != hora:
        return {
            "error": "Ese horario ya no está disponible.",
            "siguiente_disponible": {"fecha": str(fecha_libre), "hora": hora_libre} if hora_libre else None,
        }

    # 4. Registrar la visita
    visita = Visitas(
        numero=numero,
        nombre_cliente=nombre.strip()[:100],
        direccion=direccion.strip(),
        descripcion=descripcion.strip()[:100],
        fecha_visita=fecha_visita,
        hora_visita=hora_visita,
        estado="pago pendiente",
    )
    db.add(visita)
    db.flush()  # obtiene visita.id sin confirmar todavía

    # 5. Generar el link de pago; si falla, no se guarda la visita
    precio = 11.0 if DEBUG else float(PRECIO_VISITA)
    try:
        link = crear_link_pago(
            "Visita de mantenimiento", precio, f"v_{visita.id}",
            fecha_cita=fecha_visita, hora_cita=hora_visita,
        )
    except Exception as e:
        db.rollback()
        print(f"DEBUG TOOLS - error al crear link de pago: {e}")
        return {"error": "No se pudo generar el link de pago. Pide al cliente que contacte al administrador."}

    db.commit()
    return {
        "visita_registrada": True,
        "fecha_legible": _fecha_legible(fecha_visita),
        "hora": hora,
        "precio": precio,
        "link_pago": link,
        "nota": "El link expira dos horas antes de la visita.",
    }


def ejecutar_tool(nombre, args, numero, db):
    """Ejecuta la herramienta pedida y SIEMPRE devuelve un diccionario."""
    print(f"TOOL -> {nombre} {args}")
    try:
        if nombre == "consultar_disponibilidad":
            resultado = consultar_disponibilidad(db, args.get("fecha_desde"))
        elif nombre == "consultar_citas_cliente":
            resultado = consultar_citas_cliente(db, numero)
        elif nombre == "agendar_visita":
            resultado = agendar_visita(
                db, numero,
                nombre=args["nombre"], direccion=args["direccion"],
                descripcion=args["descripcion"], fecha=args["fecha"], hora=args["hora"],
            )
        else:
            resultado = {"error": f"Herramienta desconocida: {nombre}"}
    except Exception as e:
        db.rollback()
        print(f"DEBUG TOOLS - error en {nombre}: {e}")
        resultado = {"error": "Ocurrió un error interno. Pide al cliente que contacte al administrador."}

    print(f"TOOL <- {resultado}")
    return resultado