from fastapi import FastAPI
from pydantic import BaseModel
from database import SessionLocal, Cotizacion, crear_tablas
from canales.envio import enviar_whatsapp
from canales.whatsapp import router as whatsapp_router
from pagos.webhook import router as pagos_router

app = FastAPI()
crear_tablas()  # crea las tablas al arrancar el servidor

app.include_router(whatsapp_router)
app.include_router(pagos_router)

class CotizacionInput(BaseModel):
    numero: str          #FORMATO --> whatsapp:+521234567890
    nombre_cliente: str
    descripcion: str
    precio: int
    tiempo_servicio: int
    visita_id: int


@app.post("/cotizaciones")
async def crear_cotizacion(data: CotizacionInput):
    db = SessionLocal()

    cotizacion = Cotizacion(
        numero=data.numero,
        nombre_cliente=data.nombre_cliente,
        descripcion=data.descripcion,
        precio=data.precio,
        tiempo_servicio = data.tiempo_servicio,
        visita_id = data.visita_id
    )
    db.add(cotizacion)
    db.commit()
    cotizacion_id = cotizacion.id 
    mensaje = f"Hola {data.nombre_cliente}, le compartimos la cotización para el trabajo solicitado:\n\n{data.descripcion}\n\nPrecio estimado: ${data.precio} MXN\n\nPara aceptar y agendar su visita responda ACEPTO. Para cualquier duda estamos a sus órdenes al 9992717117."
    await enviar_whatsapp(data.numero, mensaje)

    db.close()
    return {"status": "cotizacion enviada", "id": cotizacion_id}

