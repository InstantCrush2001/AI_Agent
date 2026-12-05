import json
from datetime import datetime
from anthropic import Anthropic
from config import MEXICO_TZ, NUMERO_ADMIN_CORTO
from database import Historial
from agente.prompt import construir_system_prompt
from agente.tools import TOOLS, ejecutar_tool

cliente = Anthropic()

MODELO = "claude-sonnet-4-6"
MAX_TOKENS = 1024
MAX_VUELTAS = 6          # límite de idas y vueltas con herramientas por mensaje
MENSAJES_HISTORIAL = 10  # cuántos mensajes previos recuerda el agente

RESPUESTA_ERROR = (
    "Tuvimos un problema para procesar su mensaje. "
    f"Por favor intente de nuevo o comuníquese al {NUMERO_ADMIN_CORTO}."
)


def cargar_historial(db, numero):
    """Últimos mensajes del cliente en el formato que espera Claude."""
    mensajes_db = (
        db.query(Historial)
        .filter(Historial.numero == numero)
        .order_by(Historial.fecha.desc(), Historial.id.desc())
        .limit(MENSAJES_HISTORIAL)
        .all()
    )
    mensajes_db.reverse()  # del más antiguo al más reciente

    historial = []
    for m in mensajes_db:
        if not m.contenido or m.role not in ("user", "assistant"):
            continue
        if historial and historial[-1]["role"] == m.role:
            # Dos mensajes seguidos del mismo rol: se juntan en uno
            historial[-1]["content"] += "\n" + m.contenido
        else:
            historial.append({"role": m.role, "content": m.contenido})

    # La conversación que se manda a Claude debe empezar con el cliente
    while historial and historial[0]["role"] != "user":
        historial.pop(0)
    return historial


def correr_agente(numero: str, texto: str, db) -> str:
    mensajes = cargar_historial(db, numero)
    if mensajes and mensajes[-1]["role"] == "user":
        mensajes[-1]["content"] += "\n" + texto
    else:
        mensajes.append({"role": "user", "content": texto})

    system = construir_system_prompt()
    respuesta_final = None

    try:
        for _ in range(MAX_VUELTAS):
            respuesta = cliente.messages.create(
                model=MODELO,
                max_tokens=MAX_TOKENS,
                system=system,
                tools=TOOLS,
                messages=mensajes,
            )

            if respuesta.stop_reason != "tool_use":
                respuesta_final = "".join(
                    b.text for b in respuesta.content if b.type == "text"
                ).strip()
                break

            # Claude pidió herramientas: se ejecutan y se le devuelven los resultados
            mensajes.append({"role": "assistant", "content": respuesta.content})
            resultados = []
            for bloque in respuesta.content:
                if bloque.type == "tool_use":
                    salida = ejecutar_tool(bloque.name, bloque.input, numero, db)
                    resultados.append({
                        "type": "tool_result",
                        "tool_use_id": bloque.id,
                        "content": json.dumps(salida, ensure_ascii=False, default=str),
                    })
            mensajes.append({"role": "user", "content": resultados})
        else:
            print(f"DEBUG MOTOR - se alcanzó el límite de {MAX_VUELTAS} vueltas")
    except Exception as e:
        print(f"DEBUG MOTOR - error: {e}")

    if not respuesta_final:
        respuesta_final = RESPUESTA_ERROR

    ahora = datetime.now(MEXICO_TZ)
    db.add(Historial(numero=numero, role="user", contenido=texto, fecha=ahora))
    db.add(Historial(numero=numero, role="assistant", contenido=respuesta_final, fecha=ahora))
    db.commit()
    return respuesta_final