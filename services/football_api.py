import httpx
from config import FOOTBALL_API_KEY
from db.supabase_client import supabase
from datetime import datetime, timezone

BASE_URL = "https://api.football-data.org/v4"
HEADERS = {"X-Auth-Token": FOOTBALL_API_KEY}
MUNDIAL_2026_ID = 2000  # ID del Mundial en football-data.org


async def fetch_partidos_api():
    """Trae todos los partidos del Mundial desde la API"""
    async with httpx.AsyncClient() as client:
        r = await client.get(
            f"{BASE_URL}/competitions/{MUNDIAL_2026_ID}/matches",
            headers=HEADERS
        )
        r.raise_for_status()
        return r.json().get("matches", [])


async def sincronizar_partidos():
    """
    Sincroniza partidos de la API con Supabase.
    Correr una vez al inicio y luego cada hora via scheduler.
    """
    partidos = await fetch_partidos_api()
    insertados = 0
    actualizados = 0

    for p in partidos:
        partido_id = p["id"]
        local = p["homeTeam"].get("name")
        visitante = p["awayTeam"].get("name")

        # Saltar partidos sin equipos definidos (eliminatorias TBD)
        if not local or not visitante:
            continue
        fecha = p["utcDate"]
        grupo = p.get("group") or p.get("stage", "")
        jugado = p["status"] == "FINISHED"

        goles_local = p["score"]["fullTime"].get("home")
        goles_visitante = p["score"]["fullTime"].get("away")

        # Upsert por id externo
        existing = supabase.table("partidos") \
            .select("id") \
            .eq("external_id", partido_id) \
            .execute().data

        data = {
            "external_id": partido_id,
            "equipo_local": local,
            "equipo_visitante": visitante,
            "fecha": fecha,
            "grupo": grupo,
            "jugado": jugado,
            "goles_local": goles_local,
            "goles_visitante": goles_visitante
        }

        if existing:
            supabase.table("partidos") \
                .update(data) \
                .eq("external_id", partido_id) \
                .execute()
            actualizados += 1
        else:
            supabase.table("partidos").insert(data).execute()
            insertados += 1

    return {"insertados": insertados, "actualizados": actualizados}


async def get_resultados_hoy():
    """Partidos jugados hoy"""
    hoy = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    partidos = await fetch_partidos_api()
    hoy_jugados = [
        p for p in partidos
        if p["utcDate"][:10] == hoy and p["status"] == "FINISHED"
    ]
    return hoy_jugados


async def sincronizar_goleadores():
    """
    Sincroniza goleadores y asistidores del Mundial desde la API.
    Correr cada hora via scheduler.
    """
    async with httpx.AsyncClient() as client:
        r = await client.get(
            f"{BASE_URL}/competitions/{MUNDIAL_2026_ID}/scorers",
            headers=HEADERS
        )
        r.raise_for_status()
        scorers = r.json().get("scorers", [])

    if not scorers:
        return {"mensaje": "Sin datos de goleadores aun"}

    # Limpiar tabla y re-insertar
    supabase.table("goleadores").delete().neq("id", 0).execute()

    insertados = 0
    for s in scorers:
        try:
            supabase.table("goleadores").insert({
                "player_name": s["player"]["name"],
                "team": s["team"]["name"],
                "goals": s.get("goals", 0),
                "assists": s.get("assists", 0),
                "penalties": s.get("penalties", 0),
                "matches_played": s.get("playedMatches", 0)
            }).execute()
            insertados += 1
        except Exception as e:
            print(f"Error insertando goleador {s['player']['name']}: {e}")

    return {"insertados": insertados}
