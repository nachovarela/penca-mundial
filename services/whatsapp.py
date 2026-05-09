"""
Módulo centralizado de WhatsApp con soporte para mensajes interactivos.
Usa Twilio Content API para botones, listas y quick replies.
Compatible con WhatsApp Business API.
"""

from twilio.rest import Client
from config import TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_WHATSAPP_FROM
import json
import logging

logger = logging.getLogger(__name__)

# Cliente singleton
_client = None


def get_client() -> Client:
    global _client
    if _client is None:
        _client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
    return _client


# ============================================================
# Envío básico de mensajes
# ============================================================

def enviar_mensaje(to: str, body: str):
    """Envía un mensaje de texto simple por WhatsApp"""
    try:
        get_client().messages.create(
            from_=TWILIO_WHATSAPP_FROM,
            to=to,
            body=body[:1600]
        )
    except Exception as e:
        logger.error(f"Error enviando mensaje a {to}: {e}")
        raise


def broadcast(body: str, usuarios: list):
    """Envía un mensaje a una lista de usuarios"""
    for u in usuarios:
        try:
            enviar_mensaje(u["telefono"], body)
        except Exception as e:
            logger.error(f"Error broadcast a {u['telefono']}: {e}")


def broadcast_personalizado(mensaje_fn, usuarios: list):
    """Envía un mensaje personalizado a cada usuario.
    mensaje_fn(usuario) -> str o None (None = no enviar)
    """
    for u in usuarios:
        try:
            msg = mensaje_fn(u)
            if msg:
                enviar_mensaje(u["telefono"], msg)
        except Exception as e:
            logger.error(f"Error broadcast personalizado a {u['telefono']}: {e}")


# ============================================================
# Mensajes interactivos (Twilio Content API / Interactive)
# ============================================================

def enviar_botones(to: str, body: str, botones: list[dict]):
    """
    Envía mensaje con botones de acción rápida.
    botones: [{"id": "btn_1", "title": "Opción 1"}, ...]
    Máximo 3 botones, título max 20 chars.

    Usa el formato de persistent_action para WhatsApp interactive buttons.
    """
    # Construir acciones como quick replies en el body
    # WhatsApp Business API soporta interactive messages nativos
    # Para sandbox/trial, enviamos como texto con opciones numeradas
    lineas = [body, ""]
    for i, btn in enumerate(botones, 1):
        lineas.append(f"  {i}. {btn['title']}")
    lineas.append(f"\nResponde con el numero (1-{len(botones)})")

    enviar_mensaje(to, "\n".join(lineas))


def enviar_lista(to: str, header: str, body: str, items: list[dict], boton_texto: str = "Ver opciones"):
    """
    Envía mensaje con lista de opciones seleccionables.
    items: [{"id": "item_1", "title": "Partido 1", "description": "URU vs BRA - 15:00"}, ...]
    Máximo 10 items.

    En WhatsApp Business API esto sería un list message nativo.
    Para compatibilidad, enviamos como texto formateado.
    """
    lineas = [f"*{header}*", "", body, ""]
    for i, item in enumerate(items, 1):
        lineas.append(f"  {i}. {item['title']}")
        if item.get("description"):
            lineas.append(f"     {item['description']}")
    lineas.append(f"\nResponde con el numero para elegir")

    enviar_mensaje(to, "\n".join(lineas))


def enviar_menu_prediccion(to: str, partidos: list[dict]):
    """
    Envía menú interactivo para cargar predicciones.
    partidos: lista de partidos disponibles de la DB.
    """
    if not partidos:
        enviar_mensaje(to, "No hay partidos disponibles para predecir en este momento.")
        return

    lineas = ["CARGAR PREDICCION", "", "Elige el partido:"]
    for i, p in enumerate(partidos, 1):
        fecha = p["fecha"][5:16].replace("T", " ")
        grupo = f" ({p.get('grupo', '')})" if p.get("grupo") else ""
        lineas.append(f"  {i}. {p['equipo_local']} vs {p['equipo_visitante']}")
        lineas.append(f"     {fecha}{grupo}")

    lineas.append("\nResponde con el numero del partido")
    enviar_mensaje(to, "\n".join(lineas))


def enviar_confirmacion_prediccion(to: str, partido: dict, goles_l: int, goles_v: int):
    """Envía confirmación de predicción guardada con formato rico"""
    msg = (
        f"PREDICCION GUARDADA\n\n"
        f"  {partido['equipo_local']} {goles_l} - {goles_v} {partido['equipo_visitante']}\n"
        f"  Fecha: {partido['fecha'][:16].replace('T', ' ')} UTC\n\n"
        f"Suerte! Te aviso cuando termine el partido."
    )
    enviar_mensaje(to, msg)


def enviar_resultado_personal(to: str, partido: dict, prediccion: dict, usuario: dict,
                               posicion: int, total_usuarios: int):
    """Envía resultado de partido con stats personalizadas"""
    pts = prediccion["puntos_obtenidos"] if prediccion else 0

    lineas = [
        f"RESULTADO FINAL\n",
        f"  {partido['equipo_local']} {partido['goles_local']} - "
        f"{partido['goles_visitante']} {partido['equipo_visitante']}\n"
    ]

    if prediccion:
        pred_txt = f"{prediccion['goles_local']}-{prediccion['goles_visitante']}"
        if pts == 3:
            lineas.append(f"EXACTO! +3 pts (predijiste {pred_txt})")
        elif pts == 1:
            lineas.append(f"Acertaste el ganador! +1 pt (predijiste {pred_txt})")
        else:
            lineas.append(f"No fue esta vez (predijiste {pred_txt})")
    else:
        lineas.append("No cargaste prediccion para este partido")

    lineas.append(f"\nTu total: {usuario['puntos']} pts (puesto {posicion}/{total_usuarios})")

    enviar_mensaje(to, "\n".join(lineas))


def enviar_resumen_semanal(to: str, usuario: dict, stats: dict):
    """Envía resumen semanal personalizado"""
    lineas = [
        f"RESUMEN SEMANAL - {usuario['nombre']}\n",
        f"Puntos esta semana: {stats.get('puntos_semana', 0)}",
        f"Predicciones: {stats.get('predicciones_semana', 0)}",
        f"Exactos: {stats.get('exactos_semana', 0)}",
        f"Aciertos: {stats.get('aciertos_semana', 0)}",
    ]

    if stats.get("mejor_racha", 0) > 0:
        lineas.append(f"Mejor racha: {stats['mejor_racha']} aciertos seguidos")

    lineas.append(f"\nPosicion general: {stats.get('posicion', '?')}/{stats.get('total', '?')}")

    movimiento = stats.get("movimiento", 0)
    if movimiento > 0:
        lineas.append(f"Subiste {movimiento} posiciones!")
    elif movimiento < 0:
        lineas.append(f"Bajaste {abs(movimiento)} posiciones")
    else:
        lineas.append("Mantenes tu posicion")

    enviar_mensaje(to, "\n".join(lineas))


# ============================================================
# WhatsApp Business API - Templates (para migración futura)
# ============================================================

def enviar_template(to: str, template_sid: str, variables: dict = None):
    """
    Envía un mensaje usando Content Template de Twilio.
    Requiere WhatsApp Business API y templates aprobados.

    template_sid: SID del Content Template en Twilio (HXxxxxxxxxx)
    variables: dict con variables del template {"1": "valor1", "2": "valor2"}
    """
    params = {
        "from_": TWILIO_WHATSAPP_FROM,
        "to": to,
        "content_sid": template_sid,
    }
    if variables:
        params["content_variables"] = json.dumps(variables)

    try:
        get_client().messages.create(**params)
    except Exception as e:
        logger.error(f"Error enviando template a {to}: {e}")
        raise


# Content Template SIDs (configurar después de crear en Twilio Console)
# Estos se crean en https://console.twilio.com/content-editor
TEMPLATES = {
    "recordatorio_partido": None,      # HXxxxxxxxx - Template para recordatorio pre-partido
    "resultado_partido": None,          # HXxxxxxxxx - Template para resultado de partido
    "resumen_diario": None,             # HXxxxxxxxx - Template para resumen del día
    "resumen_semanal": None,            # HXxxxxxxxx - Template para resumen semanal
    "bienvenida": None,                 # HXxxxxxxxx - Template de bienvenida
    "verificacion": None,               # HXxxxxxxxx - Template con código de verificación
}
