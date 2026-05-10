from supabase import create_client
from config import SUPABASE_URL, SUPABASE_KEY

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)


def get_or_create_usuario(telefono: str, nombre: str = None):
    result = supabase.table("usuarios").select("*").eq("telefono", telefono).execute()
    if result.data:
        return result.data[0]

    nuevo = supabase.table("usuarios").insert({
        "telefono": telefono,
        "nombre": nombre or telefono
    }).execute()
    return nuevo.data[0]


def guardar_prediccion(telefono: str, partido_id: int, goles_local: int, goles_visitante: int):
    """Upsert: si ya existe prediccion para ese partido, la actualiza"""
    return supabase.table("predicciones").upsert({
        "usuario_telefono": telefono,
        "partido_id": partido_id,
        "goles_local": goles_local,
        "goles_visitante": goles_visitante
    }).execute()


def get_tabla():
    return supabase.table("usuarios") \
        .select("nombre, puntos") \
        .order("puntos", desc=True) \
        .execute().data


def get_proximos_partidos(limit: int = 5):
    return supabase.table("partidos") \
        .select("*") \
        .eq("jugado", False) \
        .order("fecha") \
        .limit(limit) \
        .execute().data


def get_partido_by_equipos(local: str, visitante: str):
    """Busca partido por nombres de equipo (case-insensitive parcial)"""
    result = supabase.table("partidos") \
        .select("*") \
        .ilike("equipo_local", f"%{local}%") \
        .ilike("equipo_visitante", f"%{visitante}%") \
        .eq("jugado", False) \
        .execute()
    return result.data[0] if result.data else None


def get_todos_usuarios():
    return supabase.table("usuarios").select("telefono, nombre, puntos").execute().data


def get_resultados_recientes(limit: int = 8):
    """Obtiene los últimos partidos terminados"""
    return supabase.table("partidos") \
        .select("*") \
        .eq("jugado", True) \
        .order("fecha", desc=True) \
        .limit(limit) \
        .execute().data


def get_goleadores(limit: int = 10):
    """Obtiene tabla de goleadores"""
    return supabase.table("goleadores") \
        .select("*") \
        .order("goals", desc=True) \
        .limit(limit) \
        .execute().data


def get_predicciones_partido(partido_id: int):
    """Obtiene todas las predicciones de un partido"""
    return supabase.table("predicciones") \
        .select("*, usuarios(nombre, puntos)") \
        .eq("partido_id", partido_id) \
        .order("puntos_obtenidos", desc=True) \
        .execute().data


def get_stats_usuario(telefono: str) -> dict:
    """Calcula stats del usuario"""
    preds = supabase.table("predicciones") \
        .select("puntos_obtenidos, partidos(jugado)") \
        .eq("usuario_telefono", telefono) \
        .execute().data

    jugadas = [p for p in preds if p.get("partidos", {}).get("jugado")]
    from services.puntos import es_exacto, es_acierto
    exactos = sum(1 for p in jugadas if es_exacto(p.get("puntos_obtenidos", 0)))
    aciertos = sum(1 for p in jugadas if es_acierto(p.get("puntos_obtenidos", 0)))
    total_puntos = sum(p.get("puntos_obtenidos", 0) for p in jugadas)

    return {
        "total_predicciones": len(preds),
        "jugadas": len(jugadas),
        "exactos": exactos,
        "aciertos": aciertos,
        "fallos": len(jugadas) - exactos - aciertos,
        "total_puntos": total_puntos,
    }


def guardar_prediccion_jugadores(telefono: str, goleador: str = None,
                                  asistidor: str = None, golero_menos_vencido: str = None,
                                  mejor_jugador: str = None):
    """Upsert: guarda o actualiza predicciones de jugadores del torneo"""
    data = {"usuario_telefono": telefono, "updated_at": "now()"}
    if goleador is not None:
        data["goleador"] = goleador
    if asistidor is not None:
        data["asistidor"] = asistidor
    if golero_menos_vencido is not None:
        data["golero_menos_vencido"] = golero_menos_vencido
    if mejor_jugador is not None:
        data["mejor_jugador"] = mejor_jugador
    return supabase.table("predicciones_jugadores").upsert(data).execute()


def get_prediccion_jugadores(telefono: str):
    """Obtiene las predicciones de jugadores de un usuario"""
    result = supabase.table("predicciones_jugadores") \
        .select("*") \
        .eq("usuario_telefono", telefono) \
        .execute()
    return result.data[0] if result.data else None


def get_resultados_torneo():
    """Obtiene los resultados reales del torneo"""
    return supabase.table("resultados_torneo") \
        .select("*") \
        .execute().data


def get_todas_predicciones_jugadores():
    """Obtiene todas las predicciones de jugadores de todos los usuarios"""
    return supabase.table("predicciones_jugadores") \
        .select("*, usuarios(nombre, puntos)") \
        .execute().data


def get_partidos_sin_prediccion(telefono: str, limit: int = 5):
    """Obtiene próximos partidos donde el usuario NO tiene predicción"""
    proximos = get_proximos_partidos(limit * 2)
    if not proximos:
        return []

    ids = [p["id"] for p in proximos]
    preds = supabase.table("predicciones") \
        .select("partido_id") \
        .eq("usuario_telefono", telefono) \
        .in_("partido_id", ids) \
        .execute().data

    pred_ids = {p["partido_id"] for p in preds}
    return [p for p in proximos if p["id"] not in pred_ids][:limit]
