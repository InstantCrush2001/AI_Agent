from database import CitaServicio, Visitas, HorarioBloqueado
from datetime import timedelta

def agenda_hoy(db, hoy):
    servicios_hoy = db.query(CitaServicio).filter( #Añade todas las citas de servicio del día actual a la variable
        CitaServicio.fecha_servicio == hoy,
        CitaServicio.estado != "cancelada" 
        ).all()
    visitas_hoy = db.query(Visitas).filter(
        Visitas.fecha_visita == hoy,
        Visitas.estado != "cancelada"
        ).all()
    bloqueados_hoy = db.query(HorarioBloqueado).filter(
        HorarioBloqueado.fecha == hoy
        ).all()
    
    agenda_hoy = []
    for v in visitas_hoy:
        if v.hora_visita:
            agenda_hoy.append(f"{v.hora_visita.strftime('%H:%M')} - visita ({v.nombre_cliente})")
    for s in servicios_hoy:
        if s.hora_servicio:
            agenda_hoy.append(f"{s.hora_servicio.strftime('%H:%M')} - servicio ({s.nombre_cliente})")
    for b in bloqueados_hoy:
        agenda_hoy.append(f"{b.hora} - bloqueado")

    agenda_hoy = sorted(agenda_hoy)

    if agenda_hoy:
        agenda_hoy_texto = "\n".join(agenda_hoy)
    else:
        agenda_hoy_texto = "Sin eventos hoy"
    
    return agenda_hoy_texto

def buscar_horario_disponible(db, fecha_inicio, isServ = True):
# Buscar si hay espacio disponible para cita de servicio
    dia_actual = fecha_inicio
    primer_horario = None
    fecha_disponible = None

    for _ in range(15):  # busca hasta 15 días adelante
    # Saltar domingos
        if dia_actual.weekday() == 6:
            dia_actual += timedelta(days=1)
            continue
        if dia_actual.weekday() == 5 or isServ == True:# Sábado o servicio
            horarios_disponibles = ["09:00", "11:00", "13:00"]
        else: # Lunes a viernes
            horarios_disponibles = ["09:00", "11:00", "13:00", "16:00"]

        servicios_dia = db.query(CitaServicio).filter( #Añade todas las citas de servicio del día actual a la variable
        CitaServicio.fecha_servicio == dia_actual,
        CitaServicio.estado != "cancelada" #Menos si está cancelada
        ).all()
        visitas_dia = db.query(Visitas).filter(
        Visitas.fecha_visita == dia_actual,
        Visitas.estado != "cancelada"
        ).all()
        bloqueados_dia = db.query(HorarioBloqueado).filter(
        HorarioBloqueado.fecha == dia_actual
        ).all()

        if isServ and len(servicios_dia) >= 1: # Si hay más de una cita en día actual, cambia de día y empieza de nuevo
                dia_actual += timedelta(days=1)
                continue

        # Calcular horarios bloqueados considerando duración
        horarios_bloq = set()

        # Bloquear por servicios existentes
        for cita in servicios_dia: #Por cada cita:
            hora_inicio = cita.hora_servicio.hour # Toma el primer elemento de la hora_servicio / 9:00 --> Toma "9"
            duracion = cita.tiempo_servicio or 2 # Carga la duración del trabajo si hay, sino considera 2 horas
            for i in range(duracion): # por cada hora de la duración:
                hora_bloq = hora_inicio + i # le suma el valor actual la hora de inicio. Se debe sumar cada hora individual dentro del rango de servicio
                if hora_bloq < 18: # si hora_bloqueada no excede las 18:00, añadir al set
                    horarios_bloq.add(f"{hora_bloq:02d}:00") 

        for visita in visitas_dia: # Bloquear por visitas existentes
            if visita.hora_visita:
                horarios_bloq.add(visita.hora_visita.strftime("%H:%M"))
        
        for b in bloqueados_dia: # Agregar horarios bloqueados manualmente
            horarios_bloq.add(b.hora)

        primer_horario = next( #Devuelve el 1° valor que encuentre disponible
            (h for h in horarios_disponibles if h not in horarios_bloq), # Itera sobre los horarios disponibles que no estén en horarios bloqueados
            None # si no, devuelve None
        )
        if primer_horario:
            fecha_disponible = dia_actual
            break  # encontró fecha disponible, sale del loop

        dia_actual += timedelta(days=1) # Si no encontró espacio en día actual, pasa al día siguiente
        print(f"Buscando agenda para: {dia_actual}")
        print(f"Visitas: {len(visitas_dia)} /// Servicios: {len(servicios_dia)}")
    return primer_horario, fecha_disponible
