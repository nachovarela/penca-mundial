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
    return supabase.table("usuarios").select("telefono, nombre").execute().data
