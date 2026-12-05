from config import MEXICO_TZ, DEBUG, ADMIN_NUMERO, NUMERO_ADMIN_CORTO, PRECIO_VISITA, DIAS, MESES
from database import Historial, Visitas, Cotizacion, CitaServicio, SesionCita
from agenda import  buscar_horario_disponible
from pagos.pagosMP import crear_link_pago
from rate_limit import verificar_limite
from canales.envio import enviar_whatsapp
from agente.prompt import construir_system_prompt
from datetime import datetime, timedelta
from anthropic import Anthropic
import json

cliente = Anthropic()

async def procesar_mensaje(numero: str, Body: str, db) -> str:
    if not DEBUG:
        if not verificar_limite(db, numero):
            return "Has excedido el límite de mensajes. Por favor intenta de nuevo en una hora."
    ahora_mexico = datetime.now(MEXICO_TZ)# + timedelta(days=3)
#BLOQUE 1- INTERCEPTAR COMANDOS SIN CLAUDE
    # ACEPTO
    if Body.strip().upper() == "ACEPTO":
        cotizacion = db.query(Cotizacion).filter( # Devuelve la 1° cotización filtrada con los sig parámetros:
            Cotizacion.numero == numero,
            Cotizacion.estado == "enviada"
        ).order_by(Cotizacion.fecha.desc()).first()

        if cotizacion: 
            cotizacion.estado = "aceptada" # Cambia estado de cotización
            dos_dias = (ahora_mexico + timedelta(days=2)).date()
            primer_horario, fecha_disponible = buscar_horario_disponible(db=db, fecha_inicio=dos_dias) #Busca horario disponible dos días posteriores

            if primer_horario: # Si se acepta la cotización, se actualiza la DB y se envia mensaje para confirmar horario
                cotizacion.hora_propuesta = primer_horario
                cotizacion.fecha_propuesta = str(fecha_disponible)
                db.commit()
                texto_respuesta = f"Excelente {cotizacion.nombre_cliente}, su cotización ha sido aceptada. El primer horario disponible para realizar el trabajo es el {fecha_disponible.strftime('%d/%m/%Y')} a las {primer_horario}. Para confirmar responda CONFIRMO. Para sugerirle otro horario responda REAGENDAR"
            else: # Si no se acepta el horario, se cierra la conexión a DB y se envía mensaje de error.
                texto_respuesta = f"Excelente {cotizacion.nombre_cliente}, su cotización ha sido aceptada. Por el momento no tenemos horarios disponibles en los próximos 15 días. Le contactaremos para agendar."
        
            db.add(Historial(numero=numero, role="user", contenido=Body, fecha = ahora_mexico))
            db.add(Historial(numero=numero, role="assistant", contenido=texto_respuesta, fecha = ahora_mexico))
            db.commit()
            return texto_respuesta
    
    # CONFIRMO
    if Body.strip().upper() == "CONFIRMO":
        cotizacion = db.query(Cotizacion).filter( #Devuelve la 1° cotización filtrada con los sig parámetros:
            Cotizacion.numero == numero,
            Cotizacion.estado == "aceptada"
        ).order_by(Cotizacion.fecha.desc()).first()

        if cotizacion: # Si hay cotización, se cargan las siguientes variables con los datos de la cotización
            cotizacion.estado = "confirmada"
            primer_horario = cotizacion.hora_propuesta
            fecha_disponible = cotizacion.fecha_propuesta

            if primer_horario: # Si hay horario establecido, se extrae la dirección del ID de la visita correspondiente y el tiempo de servicio
                visita = db.query(Visitas).filter_by(id=cotizacion.visita_id).first() 
                direccion = visita.direccion if visita else ""
                tiempo_servicio = cotizacion.tiempo_servicio if cotizacion.tiempo_servicio else 2
                
                cita = CitaServicio( # Generar cita de servicio
                    numero=numero,
                    nombre_cliente=cotizacion.nombre_cliente,
                    direccion=direccion,
                    descripcion=cotizacion.descripcion,
                    precio=cotizacion.precio,
                    tiempo_servicio = tiempo_servicio,
                    fecha_servicio=str(fecha_disponible),
                    hora_servicio=primer_horario,
                    estado="pago pendiente",
                    cotizacion_id=cotizacion.id
                )
                db.add(cita)
                db.flush() # Añade los cambios de la cita de servicio a la base de datos sin hacer commit --> cambios temporales
                print(f"DEBUG - cita servicio creada id: {cita.id}")

                # Llamar a función generadora de link de pago y enviar mensaje con ese contenido
                link = crear_link_pago(cotizacion.descripcion, float(cotizacion.precio), f"s_{cita.id}") 
                texto_respuesta = f"Su cita ha sido agendada para el {fecha_disponible} a las {primer_horario}. Para confirmarla realice el pago de ${cotizacion.precio} MXN: {link}\n\nLe recomendamos realizar el pago lo antes posible ya que este link expira en 24 horas."

            else: # Si no se encuentran horarios se envía mensaje de error.
                texto_respuesta = f"Lo sentimos, no hay horarios disponibles. Si tiene alguna duda contáctenos al {NUMERO_ADMIN_CORTO}"

            db.add(Historial(numero=numero, role="user", contenido=Body, fecha = ahora_mexico))
            db.add(Historial(numero=numero, role="assistant", contenido=texto_respuesta, fecha = ahora_mexico))
            db.commit() # Añade los cambios definitivos de la cita de servicio a la DB y al Historial
            return texto_respuesta
        else:
            servicio = db.query(CitaServicio).filter(
                CitaServicio.numero == numero,
                CitaServicio.estado.in_(["pago pendiente", "pagado"]),
                CitaServicio.fecha_servicio > ahora_mexico.date()
            ).order_by(CitaServicio.fecha.desc()).first()
            
            if servicio:
                fecha_serv = servicio.fecha_servicio 
                hora_serv = servicio.hora_servicio
                fecha_str = f"{DIAS[fecha_serv.weekday()]} {fecha_serv.day} de {MESES[fecha_serv.month - 1]}"

                if servicio.estado == "pagado":
                    texto_respuesta = f"Su cita ha sido reagendada para el {fecha_serv} a las {hora_serv}. Hasta pronto!"
                else:
                    texto_respuesta = f"Su cita ha sido reagendada para el {fecha_serv} a las {hora_serv}. Para confirmarla realice el pago en el link anteriormente enviado"
            
            db.add(Historial(numero=numero, role="user", contenido=Body, fecha = ahora_mexico))
            db.add(Historial(numero=numero, role="assistant", contenido=texto_respuesta, fecha = ahora_mexico))
            db.commit() # Añade los cambios definitivos de la cita de servicio a la DB y al Historial
            return texto_respuesta
    
    # REAGENDAR
    if Body.strip().upper() == "REAGENDAR": # Detectar la intención de reagendar
        cotizacion = db.query(Cotizacion).filter( # Devuelve la 1° cotización filtrada con los sig parámetros:
            Cotizacion.numero == numero,
            Cotizacion.estado == "aceptada",
            Cotizacion.fecha_propuesta > ahora_mexico.date()
        ).order_by(Cotizacion.fecha.desc()).first()

        if cotizacion:
            fecha_actual = cotizacion.fecha_propuesta
            dia_siguiente = fecha_actual + timedelta(days=1)
            primer_horario, fecha_disponible = buscar_horario_disponible(db=db, fecha_inicio=dia_siguiente) 

            if primer_horario:
                cotizacion.hora_propuesta = primer_horario
                cotizacion.fecha_propuesta = fecha_disponible
                fecha_str = f"{DIAS[fecha_disponible.weekday()]} {fecha_disponible.day} de {MESES[fecha_disponible.month - 1]}"
                texto_respuesta = f"Con gusto {cotizacion.nombre_cliente}. El siguiente horario disponible es el {fecha_str} a las {primer_horario}.\n\nPara confirmar responda CONFIRMO.\n\nPara sugerirle otro horario responda REAGENDAR"
                
            
            else:
                texto_respuesta = "Lo sentimos, no tenemos más horarios disponibles en los próximos 15 días. Le contactaremos para agendar."
        else:
            servicio = db.query(CitaServicio).filter(
                CitaServicio.numero == numero,
                CitaServicio.estado.in_(["pago pendiente", "pagado"]),
                CitaServicio.fecha_servicio > ahora_mexico.date()
            ).order_by(CitaServicio.fecha.desc()).first()

            if servicio:
                fecha_actual = servicio.fecha_servicio
                dia_siguiente = fecha_actual + timedelta(days=1)
                primer_horario, fecha_disponible = buscar_horario_disponible(db=db, fecha_inicio=dia_siguiente)

                if primer_horario:
                    servicio.fecha_servicio = fecha_disponible
                    servicio.hora_servicio = datetime.strptime(primer_horario, "%H:%M").time()
                    fecha_str = f"{DIAS[fecha_disponible.weekday()]} {fecha_disponible.day} de {MESES[fecha_disponible.month - 1]}"
                    texto_respuesta = f"Con gusto {servicio.nombre_cliente}. El siguiente horario disponible para su servicio es el {fecha_str} a las {primer_horario}. Para confirmar responda CONFIRMO. Para sugerirle otro horario responda REAGENDAR."
                    
                    if servicio.estado == "pagado" and servicio.fecha_servicio == ahora_mexico.date():
                        mensaje_admin = f"AVISO: {servicio.nombre_cliente} reagendó su servicio pagado para el {fecha_disponible.strftime('%d/%m/%Y')} a las {primer_horario}."
                        await enviar_whatsapp(ADMIN_NUMERO, mensaje_admin)
                else:
                    texto_respuesta = "Lo sentimos, no tenemos más horarios disponibles en los próximos 15 días. Le contactaremos para agendar."
            else:
                visita = db.query(Visitas).filter(
                    Visitas.numero == numero,
                    Visitas.estado.in_(["pago pendiente", "pagado"]),
                    Visitas.fecha_visita >= ahora_mexico.date()
                ).order_by(Visitas.fecha.desc()).first()
            
                if visita:
                    fecha_actual = visita.fecha_visita
                    dia_siguiente = fecha_actual + timedelta(days=1)
                    primer_horario, fecha_disponible = buscar_horario_disponible(db=db, fecha_inicio=dia_siguiente, isServ=False)

                    if primer_horario:
                        visita.fecha_visita = fecha_disponible
                        visita.hora_visita = datetime.strptime(primer_horario, "%H:%M").time()
                        texto_respuesta = f"Con gusto {visita.nombre_cliente}. Su visita quedaría para el {fecha_disponible.strftime('%d/%m/%Y')} a las {primer_horario}.\n\nPara sugerirle otro horario responda REAGENDAR."
                    
                        if visita.estado == "pagado" and visita.fecha_visita == ahora_mexico.date():
                            mensaje_admin = f"URGENTE: {visita.nombre_cliente} reagendó su visita de HOY para el {fecha_disponible.strftime('%d/%m/%Y')} a las {primer_horario}."
                            await enviar_whatsapp(ADMIN_NUMERO, mensaje_admin)
                            print("pasó await WA")
                        else:
                            print("ignoro WA")
                    else:
                        texto_respuesta = "Lo sentimos, no tenemos más horarios disponibles en los próximos 15 días. Le contactaremos para agendar."
                else:
                    texto_respuesta = f"No encontramos cotización ni visita activa. Si tiene alguna pregunta contáctenos al {NUMERO_ADMIN_CORTO}."

        db.add(Historial(numero=numero, role="user", contenido=Body, fecha = ahora_mexico))
        db.add(Historial(numero=numero, role="assistant", contenido=texto_respuesta, fecha = ahora_mexico))
        db.commit()
        return texto_respuesta
            
    # MOSTRAR AGENDA DEL DÍA PARA ADMIN
    if Body.strip().upper() == "AGENDA":
        if numero != ADMIN_NUMERO:
            print(f"ignoró a: {numero}")
            return None  # ignora si no es el admin, cae al Bloque 2
        
        hoy = ahora_mexico.date()
        
        visitas_hoy = db.query(Visitas).filter(
            Visitas.fecha_visita == hoy,
            Visitas.estado != "cancelada"
        ).all()
        
        servicios_hoy = db.query(CitaServicio).filter(
            CitaServicio.fecha_servicio == str(hoy),
            CitaServicio.estado != "cancelada"
        ).all()
        
        if not visitas_hoy and not servicios_hoy:
            texto_respuesta = f"No hay eventos agendados para hoy {hoy.strftime('%d/%m/%Y')}."
        else:
            lineas = [f"Agenda del {hoy.strftime('%d/%m/%Y')}:\n"]
            
            for v in visitas_hoy:
                hora = v.hora_visita.strftime('%H:%M') if v.hora_visita else "—"
                lineas.append(f"VISITA {hora} — {v.nombre_cliente} — {v.direccion} ({v.estado})")
            
            for s in servicios_hoy:
                hora = s.hora_servicio.strftime('%H:%M') if s.hora_servicio else "—"
                lineas.append(f"SERVICIO {hora} — {s.nombre_cliente} — {s.direccion} ({s.estado})")
            
            lineas.sort()  # ordena por hora
            texto_respuesta = "\n".join(lineas)
        
        db.add(Historial(numero=numero, role="user", contenido=Body, fecha = ahora_mexico))
        db.add(Historial(numero=numero, role="assistant", contenido=texto_respuesta, fecha = ahora_mexico))
        db.commit()
        return texto_respuesta

#BLOQUE 2 - LLAMAR A CLAUDE
    mensajes_db = db.query(Historial).filter( # Recupera el historial de este usuario desde la base de datos
    Historial.numero == numero
    ).order_by(Historial.fecha).all()
    
    historial = [{"role": m.role, "content": m.contenido} for m in mensajes_db] # Convierte a formato que entiende Claude
    historial.append({"role": "user", "content": Body}) # Agrega el mensaje nuevo
    db.add(Historial(numero=numero, role="user", contenido=Body, fecha = ahora_mexico)) # Guarda el mensaje del usuario en la base de datos
    db.commit()
    sesion = db.query(SesionCita).filter_by(numero=numero).first()

    datos_capturados = ""
    if sesion:
        partes = []
        if sesion.nombre:
            partes.append(f"Nombre: {sesion.nombre}")
        if sesion.direccion:
            partes.append(f"Dirección: {sesion.direccion}")
        if sesion.descripcion:
            partes.append(f"Descripción: {sesion.descripcion}")
        datos_capturados = "\n".join(partes)

    visita_pendiente = db.query(Visitas).filter(
        Visitas.numero == numero,
        Visitas.estado.in_(["pago pendiente", "pagado"]),
        Visitas.fecha_visita >= ahora_mexico.date()
    ).first()
    if visita_pendiente:
        datos_capturados += f"\n\nATENCIÓN: Este cliente ya tiene una visita programada para el {visita_pendiente.fecha_visita} a las {visita_pendiente.hora_visita}. No ofrezcas ni agendes otra visita."
        datos_capturados += f"\n\nRESPONDER: Su última visita programada aun no sucede. Puede aprovechar ese día para consultar con los técnicos y anexar los servicios que requiera a su cotización.\n\nSi tiene alguna pregunta contáctenos al {NUMERO_ADMIN_CORTO}."
    respuesta = cliente.messages.create( # Llama a Claude
        model="claude-sonnet-4-6",
        max_tokens=1024,
        system=construir_system_prompt(datos_capturados),
        messages=historial[-10:],  # solo los últimos 10 mensajes
    )
    texto_respuesta = respuesta.content[0].text
    db.add(Historial(numero=numero, role="assistant", contenido=texto_respuesta, fecha = ahora_mexico)) # Guarda la respuesta en la base de datos
    db.commit()

#BLOQUE 3 - PROCESAR RESPUESTA DE CLAUDE
    if "DATOS:" in texto_respuesta:
        try:
            inicio = texto_respuesta.find("DATOS:")
            json_raw = texto_respuesta[inicio + 6:]
            inicio_json = json_raw.find("{")
            fin_json = json_raw.rfind("}") + 1
            datos = json.loads(json_raw[inicio_json:fin_json])
            sesion = db.query(SesionCita).filter_by(numero=numero).first()
            if not sesion:
                sesion = SesionCita(numero=numero)
                db.add(sesion)

            if "nombre" in datos:
                sesion.nombre = datos["nombre"]
            if "direccion" in datos:
                sesion.direccion = datos["direccion"]
            # Estos tres datos el bot los extrae según lo indicado en System Prompt
            if "descripcion" in datos:
                sesion.descripcion = datos["descripcion"]
            if "fecha" in datos:
                sesion.fecha = datos["fecha"]
            if "hora" in datos:
                sesion.hora = datos["hora"]
            db.commit()

            if sesion.nombre and sesion.direccion:
                texto_respuesta = f"Datos registrados.\nNombre: {sesion.nombre}\nDireccion: {sesion.direccion}\nTipo de servicio: {sesion.descripcion}\nFecha propuesta: {sesion.fecha}\nHora propuesta: {sesion.hora}\n\nResponda CONTINUAR para agendar su visita"
                datos_capturados += "\n\nTODOS LOS DATOS ESTÁN COMPLETOS. Si el cliente confirma, responde ÚNICAMENTE: CITANU"
            else:
                faltantes = []
                if not sesion.nombre:
                    faltantes.append("nombre")
                if not sesion.direccion:
                    faltantes.append("dirección")
                    
                texto_respuesta = f"Aún necesito los siguientes datos: {', '.join(faltantes)}. ¿Me los podría proporcionar?"
        except Exception as e:
            print(f"DEBUG DATO - error: {e}")

    if "CITANU" in texto_respuesta: # Detectar la intención de cita
        try:
            sesion = db.query(SesionCita).filter_by(numero=numero).first()
            # No pasa a la pinche cita si DATOS no están completos. Asi que SIEMPRE estarán completos en este bloque
            cita = Visitas(
                numero=numero,
                nombre_cliente=sesion.nombre,
                direccion=sesion.direccion,
                descripcion = sesion.descripcion,
                fecha_visita = sesion.fecha,
                hora_visita = sesion.hora,
                estado="pago pendiente"
            )
            db.add(cita)
            db.flush() 
            db.commit()
            db.delete(sesion)
            db.commit()
            
            precio_visita = 11.0 if DEBUG else float(PRECIO_VISITA)
            link = crear_link_pago("Visita de mantenimiento", precio_visita, f"v_{cita.id}", fecha_cita = cita.fecha_visita, hora_cita= cita.hora_visita)
            texto_respuesta = f"Cita registrada {sesion.nombre}. El costo de la visita es $475 MXN. Aquí está tu link de pago para confirmar la cita: {link}\n\nLe recomendamos realizar el pago lo antes posible ya que este link expira dos horas antes de su visita."
        
        except Exception as e:
            print(f"DEBUG - error interno: {e}")
            texto_respuesta = "Hubo un problema al procesar tu cita. Por favor intenta de nuevo."
    
    ultimo_historial = db.query(Historial).filter(
        Historial.numero == numero,
        Historial.role == "assistant"
    ).order_by(Historial.fecha.desc()).first()

    if ultimo_historial:
        ultimo_historial.contenido = texto_respuesta
        ultimo_historial.fecha = ahora_mexico
        db.commit()

    return texto_respuesta
