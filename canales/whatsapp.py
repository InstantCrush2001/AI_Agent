from config import META_ACCESS_TOKEN, META_VERIFY_TOKEN, META_PHONE_NUMBER_ID
from fastapi import APIRouter, Response, Request
from database import SessionLocal
from procesador import procesar_mensaje
import httpx

router = APIRouter()

@router.get("/whatsapp") # HTTP GET para verificación
async def verificar_meta(request: Request):
    mode = request.query_params.get("hub.mode")
    token = request.query_params.get("hub.verify_token")
    challenge = request.query_params.get("hub.challenge")
    
    if mode == "subscribe" and token == META_VERIFY_TOKEN:
        return Response(content=challenge, media_type="text/plain")
    
    return Response(status_code=403)

@router.post("/whatsapp") # HTTP POST para mensajes
async def whatsapp_meta(request: Request):
    data = await request.json() # Lee el cuerpo de la petición de Meta y lo convierte a diccionario Python

    if data.get("object") != "whatsapp_business_account": # Si los datos son diferentes a WA los ignora
        return {"status": "ok"}

    try:# Navega la estructura anidada del JSON de Meta para llegar a los datos del mensaje
        entry = data["entry"][0]
        changes = entry["changes"][0]
        value = changes["value"]

        if "messages" not in value: # Si no hay mensajes nuevos, los ignora
            return {"status": "ok"}

        mensaje = value["messages"][0] # Navega la estructura anidada del JSON de Meta para llegar a los datos del mensaje.
        if mensaje.get("type") != "text":
            return {"status": "ok"}

        numero = f"whatsapp:+{mensaje['from']}" #Extrae los tres datos necesarios: # cliente, texto de mensaje y number ID
        Body = mensaje["text"]["body"]
        phone_number_id = value["metadata"]["phone_number_id"]

        db = SessionLocal() # Llama a procesar_mensaje
        texto_respuesta = await procesar_mensaje(numero, Body, db)
        db.close()

        async with httpx.AsyncClient() as client: #Llamar a API de META
            await client.post(
                f"https://graph.facebook.com/v18.0/{phone_number_id}/messages",
                headers={"Authorization": f"Bearer {META_ACCESS_TOKEN}"},
                json={
                    "messaging_product": "whatsapp",
                    "to": mensaje["from"],
                    "type": "text",
                    "text": {"body": texto_respuesta}
                }
            )
    except Exception as e:
        print(f"DEBUG META - error: {e}")

    return {"status": "ok"}

async def enviar_whatsapp(numero: str, mensaje: str):
    numero_limpio = numero.replace("whatsapp:+", "")
    
    async with httpx.AsyncClient() as client:
        await client.post(
            f"https://graph.facebook.com/v18.0/{META_PHONE_NUMBER_ID}/messages",
            headers={"Authorization": f"Bearer {META_ACCESS_TOKEN}"},
            json={
                "messaging_product": "whatsapp",
                "to": numero_limpio,
                "type": "text",
                "text": {"body": mensaje}
            }
        )

