# Agente OSORIO MANTENIMIENTO

Agente de IA que atiende clientes por WhatsApp: agenda visitas de diagnóstico,
envía cotizaciones y genera links de pago automáticamente.

## Características

- Conversación natural con clientes usando Claude API
- Agenda visitas y servicios según disponibilidad real
- Links de pago con MercadoPago y confirmación automática por webhook
- Comandos rápidos: ACEPTO, CONFIRMO, REAGENDAR, AGENDA (solo admin)

## Tecnologías

Python / FastAPI / PostgreSQL / SQLAlchemy / Claude API / MercadoPago / WhatsApp Cloud API

## Instalación

```bash
git clone https://github.com/tu-usuario/tu-repo.git
cd tu-repo
pip install -r requirements.txt
uvicorn main:app --reload
```

## Variables de entorno

Crea un archivo `.env` con:

| Variable            | Descripción                          |
| ------------------- | ------------------------------------ |
| `ANTHROPIC_API_KEY` | API key de Claude                    |
| `DATABASE_URL`      | Conexión a PostgreSQL                |
| `MP_ACCESS_TOKEN`   | Token de MercadoPago                 |
| `META_ACCESS_TOKEN` | Token de WhatsApp Cloud API          |
| `META_VERIFY_TOKEN` | Token de verificación del webhook    |
| `ADMIN_NUMERO`      | Número de WhatsApp del administrador |
| `PRECIO_VISITA`     | Costo de la visita de diagnóstico    |
| `BASE_URL`          | URL pública del servidor             |

## Estructura

- `main.py`: servidor, webhooks y lógica del agente
- `database.py`: modelos y conexión a la base de datos
- `pagos.py`: generación de links de pago
