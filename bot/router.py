from bot.commands import (
    cmd_predecir,
    cmd_tabla,
    cmd_fixture,
    cmd_mispuntos,
    cmd_ayuda
)
from bot.ai_agent import responder_con_ia

COMANDOS_TABLA = ["/tabla", "tabla", "puntajes"]
COMANDOS_FIXTURE = ["/fixture", "fixture", "partidos", "proximos partidos"]
COMANDOS_PUNTOS = ["/mispuntos", "mis puntos", "mispuntos"]
COMANDOS_AYUDA = ["/ayuda", "ayuda", "help", "hola", "menu"]


def es_comando(mensaje: str) -> bool:
    """Determina si el mensaje es un comando directo o va al bot IA"""
    msg = mensaje.strip().lower()
    todos_comandos = COMANDOS_TABLA + COMANDOS_FIXTURE + COMANDOS_PUNTOS + COMANDOS_AYUDA
    return msg.startswith("/predecir") or msg in todos_comandos


def enrutar(telefono: str, mensaje: str) -> str:
    msg = mensaje.strip().lower()

    if msg.startswith("/predecir"):
        return cmd_predecir(telefono, mensaje)
    elif msg in COMANDOS_TABLA:
        return cmd_tabla(telefono)
    elif msg in COMANDOS_FIXTURE:
        return cmd_fixture(telefono)
    elif msg in COMANDOS_PUNTOS:
        return cmd_mispuntos(telefono)
    elif msg in COMANDOS_AYUDA:
        return cmd_ayuda()
    else:
        # Todo lo demas va al bot IA
        respuesta = responder_con_ia(telefono, mensaje)
        print(f"[BOT IA] Respuesta: {respuesta[:200]}")
        return respuesta
