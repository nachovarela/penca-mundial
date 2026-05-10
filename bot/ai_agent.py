import anthropic
from db.supabase_client import (
    supabase, get_tabla, get_proximos_partidos,
    get_resultados_recientes, get_goleadores, get_stats_usuario,
    get_prediccion_jugadores
)
from config import ANTHROPIC_API_KEY
from datetime import datetime, timezone
from collections import defaultdict
import logging

logger = logging.getLogger(__name__)

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

# Historial de conversación en memoria (últimos N mensajes por usuario)
_history: dict = defaultdict(list)
MAX_HISTORY = 6  # últimos 3 intercambios (user + assistant)


def _add_to_history(telefono: str, role: str, content: str):
    """Agrega mensaje al historial y mantiene tamaño"""
    hist = _history[telefono]
    hist.append({"role": role, "content": content})
    if len(hist) > MAX_HISTORY:
        _history[telefono] = hist[-MAX_HISTORY:]


def build_context(telefono: str) -> str:
    """Arma el contexto actual de la penca para pasarle a Claude"""

    # Tabla de la penca
    tabla = get_tabla()
    tabla_txt = "\n".join(
        [f"{i+1}. {u['nombre']} -- {u['puntos']} pts" for i, u in enumerate(tabla[:10])]
    ) or "Sin puntos aun"

    # Próximos partidos
    proximos = get_proximos_partidos(5)
    proximos_txt = "\n".join(
        [f"- {p['equipo_local']} vs {p['equipo_visitante']} -- "
         f"{p['fecha'][:16].replace('T', ' ')} -- Grupo {p.get('grupo', '?')}"
         for p in proximos]
    ) or "Sin partidos proximos"

    # Últimos resultados
    resultados = get_resultados_recientes(5)
    resultados_txt = "\n".join(
        [f"- {r['equipo_local']} {r['goles_local']} - {r['goles_visitante']} "
         f"{r['equipo_visitante']}"
         for r in resultados]
    ) or "Sin resultados aun"

    # Goleadores
    goleadores = get_goleadores(5)
    goleadores_txt = "\n".join(
        [f"- {g['player_name']} ({g['team']}) -- {g['goals']} goles"
         for g in goleadores]
    ) or "Sin datos de goleadores"

    # Info del usuario
    usuario = supabase.table("usuarios") \
        .select("nombre, puntos") \
        .eq("telefono", telefono) \
        .execute().data
    if usuario:
        u = usuario[0]
        posicion = next(
            (i+1 for i, t in enumerate(tabla) if t["nombre"] == u["nombre"]),
            "?"
        )
        usuario_txt = f"{u['nombre']} con {u['puntos']} puntos (puesto {posicion}/{len(tabla)})"

        # Stats detalladas
        stats = get_stats_usuario(telefono)
        usuario_txt += (
            f"\nStats: {stats['exactos']} exactos, {stats['aciertos']} aciertos, "
            f"{stats['fallos']} fallos de {stats['jugadas']} partidos jugados"
        )
    else:
        usuario_txt = "usuario nuevo"

    # Predicciones del usuario
    preds = supabase.table("predicciones") \
        .select("*, partidos(equipo_local, equipo_visitante, jugado, goles_local, goles_visitante, fecha)") \
        .eq("usuario_telefono", telefono) \
        .order("created_at", desc=True) \
        .limit(10) \
        .execute().data

    preds_txt = "\n".join([
        f"- {p['partidos']['equipo_local']} {p['goles_local']} - "
        f"{p['goles_visitante']} {p['partidos']['equipo_visitante']} "
        f"({'+ ' + str(p['puntos_obtenidos']) + ' pts' if p['partidos']['jugado'] else 'pendiente'})"
        for p in preds
    ]) or "Sin predicciones aun"

    # Predicciones de jugadores
    pred_jugadores = get_prediccion_jugadores(telefono)
    if pred_jugadores:
        jugadores_txt = (
            f"Goleador: {pred_jugadores.get('goleador') or 'Sin cargar'}\n"
            f"Asistidor: {pred_jugadores.get('asistidor') or 'Sin cargar'}\n"
            f"Golero menos vencido: {pred_jugadores.get('golero_menos_vencido') or 'Sin cargar'}\n"
            f"Mejor jugador: {pred_jugadores.get('mejor_jugador') or 'Sin cargar'}"
        )
    else:
        jugadores_txt = "Sin predicciones de jugadores cargadas"

    fecha_actual = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    return f"""CONTEXTO DE LA PENCA MUNDIAL 2026

Fecha actual: {fecha_actual}

TABLA DE POSICIONES (top 10):
{tabla_txt}

PROXIMOS PARTIDOS:
{proximos_txt}

ULTIMOS RESULTADOS:
{resultados_txt}

GOLEADORES:
{goleadores_txt}

USUARIO ACTUAL: {usuario_txt}

SUS PREDICCIONES (ultimas 10):
{preds_txt}

SUS PREDICCIONES DE JUGADORES:
{jugadores_txt}

SISTEMA DE PUNTOS:
- Resultado exacto: 8 pts
- Ganador + diferencia de goles: 5 pts
- Empate correcto (no exacto): 4 pts
- Solo ganador correcto: 3 pts
- Prediccion de jugador acertada: 15 pts c/u

COMANDOS DISPONIBLES (que podes sugerirle al usuario):
- 'predecir' para cargar prediccion (menu interactivo)
- '/predecir LOCAL X - VISIT Y' para carga directa
- 'jugadores' para predecir goleador, asistidor, golero, mejor jugador
- 'mis jugadores' para ver sus predicciones de jugadores
- 'tabla' para ver ranking
- 'fixture' para proximos partidos
- 'resultados' para ultimos scores
- 'mispuntos' para sus stats
- 'goleadores' para artilleros del mundial"""


def responder_con_ia(telefono: str, mensaje: str) -> str:
    """Llama a Claude con contexto completo y historial de conversación"""

    contexto = build_context(telefono)

    system_prompt = f"""Sos el asistente de una penca del Mundial 2026 en WhatsApp.
Respondes preguntas sobre la penca, el Mundial, los participantes y los partidos.
Sos amigable, copado y conciso. Respondes SIEMPRE en espanol rioplatense (vos, che, etc).
Tus respuestas son cortas (maximo 5 lineas) porque es WhatsApp.
IMPORTANTE: No uses markdown (nada de ** ni *), no uses emojis de banderas, solo texto plano.
Si el usuario quiere hacer algo, sugerile el comando apropiado.
Si te preguntan algo que no tiene que ver con el Mundial o la penca, redirigi amablemente.

{contexto}"""

    # Construir mensajes con historial
    messages = list(_history.get(telefono, []))
    messages.append({"role": "user", "content": mensaje})

    try:
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=300,
            system=system_prompt,
            messages=messages
        )
        respuesta = response.content[0].text

        # Guardar en historial
        _add_to_history(telefono, "user", mensaje)
        _add_to_history(telefono, "assistant", respuesta)

        return respuesta

    except Exception as e:
        logger.error(f"Error Claude API: {e}")
        return (
            "Tuve un problema procesando tu consulta.\n"
            "Escribi 'ayuda' para ver los comandos disponibles."
        )
