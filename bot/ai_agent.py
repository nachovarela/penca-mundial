import anthropic
from db.supabase_client import supabase, get_tabla, get_proximos_partidos
from config import ANTHROPIC_API_KEY
from datetime import datetime, timezone

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)


def build_context(telefono: str) -> str:
    """Arma el contexto actual de la penca para pasarle a Claude"""

    # Tabla de la penca
    tabla = get_tabla()
    tabla_txt = "\n".join(
        [f"{i+1}. {u['nombre']} -- {u['puntos']} pts" for i, u in enumerate(tabla)]
    ) or "Sin puntos aun"

    # Proximos partidos
    proximos = get_proximos_partidos(5)
    proximos_txt = "\n".join(
        [f"- {p['equipo_local']} vs {p['equipo_visitante']} -- {p['fecha'][:16].replace('T', ' ')}"
         for p in proximos]
    ) or "Sin partidos proximos"

    # Info del usuario
    usuario = supabase.table("usuarios") \
        .select("nombre, puntos") \
        .eq("telefono", telefono) \
        .execute().data
    usuario_txt = f"{usuario[0]['nombre']} con {usuario[0]['puntos']} puntos" \
        if usuario else "usuario nuevo"

    # Predicciones del usuario
    preds = supabase.table("predicciones") \
        .select("*, partidos(equipo_local, equipo_visitante, jugado, goles_local, goles_visitante)") \
        .eq("usuario_telefono", telefono) \
        .execute().data

    preds_txt = "\n".join([
        f"- {p['partidos']['equipo_local']} {p['goles_local']} - "
        f"{p['goles_visitante']} {p['partidos']['equipo_visitante']} "
        f"({'+ ' + str(p['puntos_obtenidos']) + ' pts' if p['partidos']['jugado'] else 'pendiente'})"
        for p in preds
    ]) or "Sin predicciones aun"

    fecha_actual = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    return f"""
CONTEXTO DE LA PENCA MUNDIAL 2026

Fecha actual: {fecha_actual}

TABLA DE POSICIONES:
{tabla_txt}

PROXIMOS PARTIDOS:
{proximos_txt}

USUARIO ACTUAL: {usuario_txt}

SUS PREDICCIONES:
{preds_txt}
"""


def responder_con_ia(telefono: str, mensaje: str) -> str:
    """Llama a Claude con contexto completo de la penca"""

    contexto = build_context(telefono)

    system_prompt = f"""Sos el asistente de una penca del Mundial 2026 en WhatsApp.
Respondes preguntas sobre la penca, el Mundial, los participantes y los partidos.
Sos amigable y conciso. Respondes SIEMPRE en espanol rioplatense (vos, che, etc).
Tus respuestas son cortas (maximo 4 lineas) porque es WhatsApp.
IMPORTANTE: No uses markdown (nada de ** ni *), no uses emojis de banderas, solo texto plano.
Si te preguntan algo que no tiene que ver con el Mundial o la penca, redirigi amablemente la conversacion.

{contexto}"""

    try:
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=300,
            system=system_prompt,
            messages=[
                {"role": "user", "content": mensaje}
            ]
        )
        return response.content[0].text

    except Exception as e:
        print(f"Error Claude API: {e}")
        return (
            "Tuve un problema procesando tu consulta.\n"
            "Escribi *ayuda* para ver los comandos disponibles."
        )
