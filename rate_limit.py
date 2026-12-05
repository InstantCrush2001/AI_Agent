from config import MEXICO_TZ, MAX_MENSAJES, VENTANA_MINUTOS
from datetime import datetime
from database import RateLimiter

def verificar_limite(db, numero: str) -> bool: # "-> bool" indica que la función devuelve bool
    ahora_mexico = datetime.now(MEXICO_TZ)# + timedelta(days=3)
    registro = db.query(RateLimiter).filter_by(numero=numero).first()

    if not registro:
        db.add(RateLimiter(numero=numero, cantidad=1, ventana_inicio=ahora_mexico))
        db.commit()
        return True  # permitir

    # Verificar si la ventana expiró
    tiempo_transcurrido = (ahora_mexico - registro.ventana_inicio.replace(tzinfo=MEXICO_TZ)).total_seconds() / 60

    if tiempo_transcurrido > VENTANA_MINUTOS:
        # Reiniciar ventana
        registro.cantidad = 1
        registro.ventana_inicio = ahora_mexico
        db.commit()
        return True  # permitir

    if registro.cantidad >= MAX_MENSAJES:
        return False  # bloquear

    registro.cantidad += 1
    db.commit()
    return True  # permitir