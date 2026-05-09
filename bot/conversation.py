"""
Manejo de estado de conversación para flujos multi-paso.
Almacena estado en memoria (se pierde al reiniciar, lo cual es aceptable
para flujos cortos como cargar predicciones).
"""

from datetime import datetime, timezone, timedelta
from typing import Optional

# Estado de conversaciones activas: {telefono: ConversationState}
_conversations: dict = {}

# Tiempo máximo de inactividad antes de limpiar el estado (minutos)
TIMEOUT_MINUTES = 10


class ConversationState:
    def __init__(self, flow: str, step: str, data: dict = None):
        self.flow = flow          # "predecir", "consultar", etc.
        self.step = step          # paso actual del flujo
        self.data = data or {}    # datos acumulados
        self.updated_at = datetime.now(timezone.utc)

    def is_expired(self) -> bool:
        return datetime.now(timezone.utc) - self.updated_at > timedelta(minutes=TIMEOUT_MINUTES)

    def advance(self, step: str, **kwargs):
        self.step = step
        self.data.update(kwargs)
        self.updated_at = datetime.now(timezone.utc)


def get_state(telefono: str) -> Optional[ConversationState]:
    """Obtiene el estado de conversación si existe y no expiró"""
    state = _conversations.get(telefono)
    if state and state.is_expired():
        clear_state(telefono)
        return None
    return state


def set_state(telefono: str, flow: str, step: str, **data) -> ConversationState:
    """Crea o reemplaza el estado de conversación"""
    state = ConversationState(flow, step, data)
    _conversations[telefono] = state
    return state


def clear_state(telefono: str):
    """Limpia el estado de conversación"""
    _conversations.pop(telefono, None)


def cleanup_expired():
    """Limpia estados expirados (llamar periódicamente)"""
    expired = [tel for tel, state in _conversations.items() if state.is_expired()]
    for tel in expired:
        del _conversations[tel]
