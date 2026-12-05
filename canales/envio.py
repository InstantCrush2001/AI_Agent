from config import META_ACCESS_TOKEN, META_PHONE_NUMBER_ID
import httpx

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
