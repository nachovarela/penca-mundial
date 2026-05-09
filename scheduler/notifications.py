from apscheduler.schedulers.asyncio import AsyncIOScheduler
from services.football_api import sincronizar_partidos, get_resultados_hoy, sincronizar_goleadores
from services.puntos import procesar_partido_terminado
from db.supabase_client import supabase, get_todos_usuarios, get_tabla
from twilio.rest import Client
from config import TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_WHATSAPP_FROM
from datetime import datetime, timedelta, timezone

scheduler = AsyncIOScheduler()
twilio_client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)


def enviar_mensaje(telefono: str, texto: str):
    """Envia un mensaje de WhatsApp via Twilio"""
    twilio_client.messages.create(
        from_=TWILIO_WHATSAPP_FROM,
        to=telefono,
        body=texto
    )


def broadcast(texto: str):
    """Envia un mensaje a todos los usuarios registrados"""
    for usuario in get_todos_usuarios():
        try:
            enviar_mensaje(usuario["telefono"], texto)
        except Exception as e:
            print(f"Error enviando a {usuario['telefono']}: {e}")


# =============================================
# JOB 1: Sincronizar partidos + calcular puntos
# Cada hora
# =============================================
async def job_sincronizar():
    """Sincroniza partidos y procesa resultados nuevos"""
    print("Sincronizando partidos...")
    result = await sincronizar_partidos()
    print(f"  {result}")

    # Procesar partidos terminados
    terminados = supabase.table("partidos") \
        .select("id") \
        .eq("jugado", True) \
        .execute().data

    for p in terminados:
        procesar_partido_terminado(p["id"])


# =============================================
# JOB 2: Recordatorio 1h antes de cada partido
# Se ejecuta cada 30 min y chequea partidos proximos
# =============================================
async def job_recordatorio_pre_partido():
    """Avisa 1 hora antes de cada partido para cargar predicciones"""
    ahora = datetime.now(timezone.utc)
    en_una_hora = ahora + timedelta(hours=1)

    # Buscar partidos que empiezan en ~1 hora (ventana de 30 min)
    partidos = supabase.table("partidos") \
        .select("*") \
        .eq("jugado", False) \
        .gte("fecha", ahora.isoformat()) \
        .lte("fecha", en_una_hora.isoformat()) \
        .execute().data

    for p in partidos:
        # Ver quien NO cargo prediccion aun
        predicciones = supabase.table("predicciones") \
            .select("usuario_telefono") \
            .eq("partido_id", p["id"]) \
            .execute().data

        telefonos_con_pred = {pred["usuario_telefono"] for pred in predicciones}
        todos = get_todos_usuarios()

        hora_partido = p["fecha"][11:16]
        mensaje_base = (
            f"ARRANCA EN 1 HORA!\n\n"
            f"  {p['equipo_local']} vs {p['equipo_visitante']}\n"
            f"  Hora: {hora_partido} UTC\n\n"
        )

        for usuario in todos:
            tel = usuario["telefono"]
            if tel in telefonos_con_pred:
                # Ya cargo prediccion, solo recordar el partido
                enviar_mensaje(tel, mensaje_base + "Ya tenes tu prediccion cargada. Suerte!")
            else:
                # No cargo prediccion, apurar!
                enviar_mensaje(
                    tel,
                    mensaje_base +
                    "Todavia no cargaste prediccion!\n"
                    f"Usa: /predecir {p['equipo_local'][:3].upper()} X - "
                    f"{p['equipo_visitante'][:3].upper()} Y"
                )


# =============================================
# JOB 3: Notificacion de partido terminado
# Cuando se detecta un resultado nuevo
# =============================================
async def job_notificar_resultado():
    """Notifica cuando un partido termina con resultado y puntos"""
    # Buscar partidos terminados en la ultima hora
    hace_una_hora = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()

    partidos = supabase.table("partidos") \
        .select("*") \
        .eq("jugado", True) \
        .gte("fecha", hace_una_hora) \
        .execute().data

    for p in partidos:
        # Chequear si ya notificamos (usando un campo o simplemente re-enviar)
        predicciones = supabase.table("predicciones") \
            .select("*, usuarios(nombre)") \
            .eq("partido_id", p["id"]) \
            .order("puntos_obtenidos", desc=True) \
            .execute().data

        if not predicciones:
            continue

        lineas = [
            f"TERMINO EL PARTIDO!\n\n"
            f"  {p['equipo_local']} {p['goles_local']} - "
            f"{p['goles_visitante']} {p['equipo_visitante']}\n\n"
            f"Puntos ganados:\n"
        ]

        for pred in predicciones:
            nombre = pred.get("usuarios", {}).get("nombre", "?")
            pts = pred["puntos_obtenidos"]
            pred_txt = f"{pred['goles_local']}-{pred['goles_visitante']}"
            if pts == 3:
                lineas.append(f"  {nombre}: +3 pts (EXACTO! {pred_txt})")
            elif pts == 1:
                lineas.append(f"  {nombre}: +1 pt (acerto ganador, {pred_txt})")
            else:
                lineas.append(f"  {nombre}: 0 pts ({pred_txt})")

        mensaje = "\n".join(lineas)
        broadcast(mensaje)


# =============================================
# JOB 4: Resumen diario a las 22:00 UTC
# =============================================
async def job_resumen_diario():
    """Envia resumen del dia con resultados y tabla"""
    resultados = await get_resultados_hoy()
    if not resultados:
        return

    tabla = supabase.table("usuarios") \
        .select("nombre, puntos") \
        .order("puntos", desc=True) \
        .limit(5) \
        .execute().data

    lineas = ["RESUMEN DEL DIA\n"]

    for r in resultados:
        gl = r["score"]["fullTime"]["home"]
        gv = r["score"]["fullTime"]["away"]
        lineas.append(
            f"  {r['homeTeam']['name']} {gl} - {gv} {r['awayTeam']['name']}"
        )

    lineas.append("\nTop 5 tabla:")
    for i, u in enumerate(tabla):
        lineas.append(f"  {i+1}. {u['nombre']} -- {u['puntos']} pts")

    broadcast("\n".join(lineas))


# =============================================
# JOB 5: Recordatorio diario de partidos del dia
# A las 8:00 UTC (mañana en Sudamerica)
# =============================================
async def job_partidos_del_dia():
    """A la mañana avisa que partidos hay hoy"""
    hoy = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    partidos = supabase.table("partidos") \
        .select("*") \
        .eq("jugado", False) \
        .gte("fecha", f"{hoy}T00:00:00") \
        .lte("fecha", f"{hoy}T23:59:59") \
        .execute().data

    if not partidos:
        return

    lineas = ["PARTIDOS DE HOY\n"]
    for p in partidos:
        hora = p["fecha"][11:16]
        lineas.append(f"  {p['equipo_local']} vs {p['equipo_visitante']} - {hora} UTC")

    lineas.append("\nNo te olvides de cargar tus predicciones!")
    lineas.append("Usa: /predecir LOCAL X - VISIT Y")

    broadcast("\n".join(lineas))


# =============================================
# Iniciar todos los jobs
# =============================================
def iniciar_scheduler():
    # Sincronizar partidos y calcular puntos cada hora
    scheduler.add_job(
        job_sincronizar,
        "interval", hours=1,
        id="sincronizar"
    )

    # Chequear partidos proximos cada 30 min (para recordatorio 1h antes)
    scheduler.add_job(
        job_recordatorio_pre_partido,
        "interval", minutes=30,
        id="recordatorio_pre_partido"
    )

    # Chequear resultados nuevos cada 15 min
    scheduler.add_job(
        job_notificar_resultado,
        "interval", minutes=15,
        id="notificar_resultado"
    )

    # Resumen diario a las 22:00 UTC
    scheduler.add_job(
        job_resumen_diario,
        "cron", hour=22, minute=0,
        id="resumen_diario"
    )

    # Partidos del dia a las 8:00 UTC
    scheduler.add_job(
        job_partidos_del_dia,
        "cron", hour=8, minute=0,
        id="partidos_del_dia"
    )

    # Sincronizar goleadores cada hora (junto con partidos)
    scheduler.add_job(
        job_sincronizar_goleadores,
        "interval", hours=1,
        id="sincronizar_goleadores"
    )

    scheduler.start()
    print("Scheduler iniciado con 6 jobs activos")


async def job_sincronizar_goleadores():
    """Sincroniza tabla de goleadores desde football-data.org"""
    print("Sincronizando goleadores...")
    try:
        result = await sincronizar_goleadores()
        print(f"  Goleadores: {result}")
    except Exception as e:
        print(f"  Error sincronizando goleadores: {e}")
