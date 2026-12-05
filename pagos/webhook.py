import mercadopago
from config import DEBUG, MP_ACCESS_TOKEN
from fastapi import APIRouter, Request
from database import SessionLocal,Visitas,CitaServicio
from canales.envio import enviar_whatsapp

router = APIRouter()

@router.post("/webhook/mercadopago")
async def webhook_mercadopago(request: Request):
    data = await request.json()

    if DEBUG: 
        orden_id = data.get("orden_id") #DEBUG sin pago
    else:
        # MercadoPago manda diferentes tipos de notificaciones, solo nos interesan las de pagos aprobados
        if data.get("type") != "payment":
            return {"status": "ok"}  # ignorar notificaciones que no son de pago
        
        # Consultamos el pago para obtener los detalles
        payment_id = data["data"]["id"]  
        sdk = mercadopago.SDK(MP_ACCESS_TOKEN)
        payment = sdk.payment().get(payment_id)
        payment_info = payment["response"]
            
        if payment_info["status"] != "approved":
            return {"status": "ok"}  # ignorar pagos no aprobados
        
        orden_id = payment_info["external_reference"]
    
    db = SessionLocal()
    mensaje = None
    numero = None
    registro = None

    if str(orden_id).startswith("v_"):
        id_fil = int(str(orden_id).replace("v_",""))
        registro = db.query(Visitas).filter_by(id=id_fil).first()
        if registro:
            registro.estado = "pagado"
            db.commit()
            mensaje = f"Pago recibido. Su visita para diagnóstico ha sido confirmada para el {registro.fecha_visita} a las {registro.hora_visita}. Gracias {registro.nombre_cliente}."
            numero = registro.numero
    elif str(orden_id).startswith("s_"):
        id_fil = int(str(orden_id).replace("s_",""))
        registro = db.query(CitaServicio).filter_by(id=id_fil).first()
        if registro:
            registro.estado = "pagado"
            db.commit()
            mensaje = f"Pago recibido. Su cita de servicio ha sido confirmada para el {registro.fecha_servicio} a las {registro.hora_servicio}. Gracias {registro.nombre_cliente}."
            numero = registro.numero
    else:
        db.close()
        return {"status": "ok"}
    
    if registro and mensaje and numero:
        await enviar_whatsapp(numero, mensaje)

    db.close()
    return {"status": "ok"}