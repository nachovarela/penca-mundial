from bot.commands import (
    cmd_predecir,
    cmd_predecir_interactivo,
    cmd_tabla,
    cmd_fixture,
    cmd_mispuntos,
    cmd_ayuda,
    cmd_goleadores,
    cmd_resultados,
    cmd_jugadores_interactivo,
    cmd_mis_jugadores,
)
from bot.ai_agent import responder_con_ia
from bot.conversation import get_state, clear_state

COMANDOS_TABLA = ["/tabla", "tabla", "puntajes", "ranking"]
COMANDOS_FIXTURE = ["/fixture", "fixture", "partidos", "proximos partidos", "proximos"]
COMANDOS_PUNTOS = ["/mispuntos", "mis puntos", "mispuntos", "puntos"]
COMANDOS_AYUDA = ["/ayuda", "ayuda", "help", "hola", "menu", "inicio"]
COMANDOS_PREDECIR_MENU = ["/predecir", "predecir", "cargar", "cargar prediccion"]
COMANDOS_GOLEADORES = ["/goleadores", "goleadores", "goles", "artilleros"]
COMANDOS_RESULTADOS = ["/resultados", "resultados", "scores"]
COMANDOS_JUGADORES = ["/jugadores", "jugadores", "prediccion jugadores", "cargar jugadores"]
COMANDOS_MIS_JUGADORES = ["mis jugadores", "misjugadores"]
COMANDO_CANCELAR = ["cancelar", "salir", "volver", "atras"]


def es_comando(mensaje: str) -> bool:
    """Determina si el mensaje es un comando directo o va al bot IA"""
    msg = mensaje.strip().lower()
    todos = (COMANDOS_TABLA + COMANDOS_FIXTURE + COMANDOS_PUNTOS +
             COMANDOS_AYUDA + COMANDOS_PREDECIR_MENU + COMANDOS_GOLEADORES +
             COMANDOS_RESULTADOS + COMANDOS_JUGADORES + COMANDOS_MIS_JUGADORES +
             COMANDO_CANCELAR)

    # Comando directo con formato /predecir URU 2 - BRA 1
    if msg.startswith("/predecir ") and len(msg) > 11:
        return True

    # Comando exacto o número de selección en flujo
    return msg in todos or msg.isdigit()


def enrutar(telefono: str, mensaje: str) -> str:
    msg = mensaje.strip().lower()

    # Cancelar flujo activo
    if msg in COMANDO_CANCELAR:
        state = get_state(telefono)
        if state:
            clear_state(telefono)
            return "Cancelado. Escribe 'ayuda' para ver los comandos."
        return cmd_ayuda()

    # Si hay un flujo activo (ej: seleccionando partido para predicción)
    state = get_state(telefono)
    if state and state.flow == "predecir":
        return cmd_predecir_interactivo(telefono, mensaje, state)
    if state and state.flow == "jugadores":
        return cmd_jugadores_interactivo(telefono, mensaje, state)

    # Comando directo /predecir URU 2 - BRA 1
    if msg.startswith("/predecir ") and len(msg) > 11:
        return cmd_predecir(telefono, mensaje)

    # Menú de predicción interactivo
    if msg in COMANDOS_PREDECIR_MENU:
        return cmd_predecir_interactivo(telefono, mensaje, None)

    # Menú de predicción de jugadores
    if msg in COMANDOS_JUGADORES:
        return cmd_jugadores_interactivo(telefono, mensaje, None)
    if msg in COMANDOS_MIS_JUGADORES:
        return cmd_mis_jugadores(telefono)

    if msg in COMANDOS_TABLA:
        return cmd_tabla(telefono)
    elif msg in COMANDOS_FIXTURE:
        return cmd_fixture(telefono)
    elif msg in COMANDOS_PUNTOS:
        return cmd_mispuntos(telefono)
    elif msg in COMANDOS_GOLEADORES:
        return cmd_goleadores()
    elif msg in COMANDOS_RESULTADOS:
        return cmd_resultados()
    elif msg in COMANDOS_AYUDA:
        return cmd_ayuda()
    else:
        # Todo lo demás va al bot IA
        respuesta = responder_con_ia(telefono, mensaje)
        return respuesta
