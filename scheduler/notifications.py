from apscheduler.schedulers.asyncio import AsyncIOScheduler
from services.football_api import sincronizar_partidos, get_resultados_hoy, sincronizar_goleadores
from services.puntos import procesar_partido_terminado
from services.whatsapp import (
    enviar_mensaje, broadcast, broadcast_personalizado,
    enviar_resultado_personal, enviar_resumen_semanal
)
from db.supabase_client import (
    supabase, get_todos_usuarios, get_tabla,
    get_predicciones_partido, get_stats_usuario, get_partidos_sin_prediccion
)
from datetime import datetime, timedelta, timezone
import logging

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()


# =============================================
# JOB 1: Sincronizar partidos + calcular puntos
# Cada hora
# =============================================
async def job_sincronizar():
    """Sincroniza partidos y procesa resultados nuevos"""
    logger.info("Sincronizando partidos...")
    result = await sincronizar_partidos()
    logger.info(f"  {result}")

    # Procesar partidos terminados
    terminados = supabase.table("partidos") \
        .select("id") \
        .eq("jugado", True) \
        .execute().data

    for p in terminados:
        procesar_partido_terminado(p["id"])


# =============================================
# JOB 2: Recordatorio 1h antes de cada partido
# MEJORADO: personalizado por usuario
# =============================================
async def job_recordatorio_pre_partido():
    """Avisa 1 hora antes con info personalizada"""
    ahora = datetime.now(timezone.utc)
    en_una_hora = ahora + timedelta(hours=1)

    partidos = supabase.table("partidos") \
        .select("*") \
        .eq("jugado", False) \
        .gte("fecha", ahora.isoformat()) \
        .lte("fecha", en_una_hora.isoformat()) \
        .execute().data

    for p in partidos:
        predicciones = supabase.table("predicciones") \
            .select("usuario_telefono, goles_local, goles_visitante") \
            .eq("partido_id", p["id"]) \
            .execute().data

        preds_map = {pred["usuario_telefono"]: pred for pred in predicciones}
        todos = get_todos_usuarios()
        hora_partido = p["fecha"][11:16]

        def hacer_mensaje(usuario):
            tel = usuario["telefono"]
            pred = preds_map.get(tel)

            lineas = [
                f"ARRANCA EN 1 HORA!\n",
                f"  {p['equipo_local']} vs {p['equipo_visitante']}",
                f"  Hora: {hora_partido} UTC\n",
            ]

            if pred:
                lineas.append(
                    f"Tu prediccion: {pred['goles_local']}-{pred['goles_visitante']}"
                )
                lineas.append("Ya estas listo. Suerte!")
            else:
                lineas.append("Todavia no cargaste prediccion!")
                lineas.append("Escribe 'predecir' para cargarla rapido")

            return "\n".join(lineas)

        broadcast_personalizado(hacer_mensaje, todos)


# =============================================
# JOB 3: Notificación de partido terminado
# MEJORADO: resultado personalizado por usuario
# =============================================
async def job_notificar_resultado():
    """Notifica resultado con stats personalizadas por usuario"""
    hace_una_hora = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()

    partidos = supabase.table("partidos") \
        .select("*") \
        .eq("jugado", True) \
        .gte("fecha", hace_una_hora) \
        .execute().data

    for p in partidos:
        predicciones = get_predicciones_partido(p["id"])
        todos = get_todos_usuarios()
        tabla = get_tabla()
        total_usuarios = len(tabla)

        # Mapa de predicciones por teléfono
        preds_map = {}
        for pred in predicciones:
            tel = pred.get("usuario_telefono")
            if tel:
                preds_map[tel] = pred

        # Ranking de predicciones para este partido
        ranking_txt = []
        for pred in predicciones[:5]:
            nombre = pred.get("usuarios", {}).get("nombre", "?")
            pts = pred.get("puntos_obtenidos", 0)
            pred_txt = f"{pred['goles_local']}-{pred['goles_visitante']}"
            if pts == 3:
                ranking_txt.append(f"  {nombre}: +3 (EXACTO! {pred_txt})")
            elif pts == 1:
                ranking_txt.append(f"  {nombre}: +1 ({pred_txt})")
            else:
                ranking_txt.append(f"  {nombre}: 0 ({pred_txt})")

        def hacer_mensaje(usuario):
            tel = usuario["telefono"]
            pred = preds_map.get(tel)
            posicion = next(
                (i+1 for i, t in enumerate(tabla) if t["nombre"] == usuario["nombre"]),
                "?"
            )

            lineas = [
                f"RESULTADO FINAL\n",
                f"  {p['equipo_local']} {p['goles_local']} - "
                f"{p['goles_visitante']} {p['equipo_visitante']}\n",
            ]

            # Resultado personal
            if pred:
                pts = pred.get("puntos_obtenidos", 0)
                pred_txt = f"{pred['goles_local']}-{pred['goles_visitante']}"
                if pts == 3:
                    lineas.append(f"EXACTO! +3 pts (predijiste {pred_txt})")
                elif pts == 1:
                    lineas.append(f"Acertaste el ganador! +1 pt ({pred_txt})")
                else:
                    lineas.append(f"No fue esta vez ({pred_txt})")
            else:
                lineas.append("No cargaste prediccion")

            # Posición actualizada
            lineas.append(f"\nTu total: {usuario.get('puntos', 0)} pts (puesto {posicion}/{total_usuarios})")

            # Cómo les fue a los demás
            if ranking_txt:
                lineas.append("\nPredicciones:")
                lineas.extend(ranking_txt)

            return "\n".join(lineas)

        broadcast_personalizado(hacer_mensaje, todos)


# =============================================
# JOB 4: Resumen diario a las 22:00 UTC
# MEJORADO: con más stats
# =============================================
async def job_resumen_diario():
    """Resumen del día con resultados, tabla y stats"""
    resultados = await get_resultados_hoy()
    if not resultados:
        return

    tabla = get_tabla()
    top5 = tabla[:5] if tabla else []

    lineas = ["RESUMEN DEL DIA\n"]

    # Resultados del día
    for r in resultados:
        gl = r["score"]["fullTime"]["home"]
        gv = r["score"]["fullTime"]["away"]
        lineas.append(
            f"  {r['homeTeam']['name']} {gl} - {gv} {r['awayTeam']['name']}"
        )

    # Top 5
    if top5:
        lineas.append("\nRanking:")
        medals = ["1.", "2.", "3."]
        for i, u in enumerate(top5):
            pos = medals[i] if i < 3 else f"{i+1}."
            lineas.append(f"  {pos} {u['nombre']} -- {u['puntos']} pts")

    # Stats del día
    partidos_hoy = len(resultados)
    lineas.append(f"\n{partidos_hoy} partidos jugados hoy")

    # Próximos partidos de mañana
    manana = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%d")
    proximos = supabase.table("partidos") \
        .select("equipo_local, equipo_visitante, fecha") \
        .eq("jugado", False) \
        .gte("fecha", f"{manana}T00:00:00") \
        .lte("fecha", f"{manana}T23:59:59") \
        .execute().data

    if proximos:
        lineas.append(f"\nManana hay {len(proximos)} partidos!")
        for p in proximos[:3]:
            lineas.append(f"  {p['equipo_local']} vs {p['equipo_visitante']}")

    broadcast("\n".join(lineas), get_todos_usuarios())


# =============================================
# JOB 5: Partidos del día (mañana, 8:00 UTC)
# MEJORADO: personalizado con predicciones faltantes
# =============================================
async def job_partidos_del_dia():
    """Aviso matutino personalizado con partidos sin predicción"""
    hoy = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    partidos = supabase.table("partidos") \
        .select("*") \
        .eq("jugado", False) \
        .gte("fecha", f"{hoy}T00:00:00") \
        .lte("fecha", f"{hoy}T23:59:59") \
        .execute().data

    if not partidos:
        return

    todos = get_todos_usuarios()
    ids_partidos = [p["id"] for p in partidos]

    def hacer_mensaje(usuario):
        tel = usuario["telefono"]

        # Ver cuáles ya predijo
        preds = supabase.table("predicciones") \
            .select("partido_id") \
            .eq("usuario_telefono", tel) \
            .in_("partido_id", ids_partidos) \
            .execute().data
        pred_ids = {p["partido_id"] for p in preds}

        sin_pred = [p for p in partidos if p["id"] not in pred_ids]
        con_pred = [p for p in partidos if p["id"] in pred_ids]

        lineas = [f"PARTIDOS DE HOY\n"]

        for p in partidos:
            hora = p["fecha"][11:16]
            estado = " (ya predijiste)" if p["id"] in pred_ids else ""
            lineas.append(f"  {p['equipo_local']} vs {p['equipo_visitante']} - {hora} UTC{estado}")

        if sin_pred:
            lineas.append(f"\nTe faltan {len(sin_pred)} predicciones!")
            lineas.append("Escribe 'predecir' para cargarlas")
        else:
            lineas.append("\nTenes todas las predicciones cargadas!")

        return "\n".join(lineas)

    broadcast_personalizado(hacer_mensaje, todos)


# =============================================
# JOB 6: Sincronizar goleadores
# =============================================
async def job_sincronizar_goleadores():
    """Sincroniza tabla de goleadores desde football-data.org"""
    logger.info("Sincronizando goleadores...")
    try:
        result = await sincronizar_goleadores()
        logger.info(f"  Goleadores: {result}")
    except Exception as e:
        logger.error(f"  Error sincronizando goleadores: {e}")


# =============================================
# JOB 7 (NUEVO): Resumen semanal - Domingos 20:00 UTC
# =============================================
async def job_resumen_semanal():
    """Envía resumen semanal personalizado con stats"""
    hace_una_semana = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()

    todos = get_todos_usuarios()
    tabla = get_tabla()
    total = len(tabla)

    for usuario in todos:
        tel = usuario["telefono"]
        try:
            # Predicciones de la semana
            preds_semana = supabase.table("predicciones") \
                .select("puntos_obtenidos, partidos(jugado, fecha)") \
                .eq("usuario_telefono", tel) \
                .gte("created_at", hace_una_semana) \
                .execute().data

            jugadas = [p for p in preds_semana if p.get("partidos", {}).get("jugado")]
            exactos = sum(1 for p in jugadas if p.get("puntos_obtenidos") == 3)
            aciertos = sum(1 for p in jugadas if p.get("puntos_obtenidos") == 1)
            puntos_semana = sum(p.get("puntos_obtenidos", 0) for p in jugadas)

            posicion = next(
                (i+1 for i, t in enumerate(tabla) if t["nombre"] == usuario["nombre"]),
                None
            )

            if posicion is None:
                continue

            stats = {
                "puntos_semana": puntos_semana,
                "predicciones_semana": len(preds_semana),
                "exactos_semana": exactos,
                "aciertos_semana": aciertos,
                "mejor_racha": 0,
                "posicion": posicion,
                "total": total,
                "movimiento": 0,
            }

            enviar_resumen_semanal(tel, usuario, stats)

        except Exception as e:
            logger.error(f"Error resumen semanal para {tel}: {e}")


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

    # Chequear partidos próximos cada 30 min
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

    # Partidos del día a las 8:00 UTC
    scheduler.add_job(
        job_partidos_del_dia,
        "cron", hour=8, minute=0,
        id="partidos_del_dia"
    )

    # Sincronizar goleadores cada hora
    scheduler.add_job(
        job_sincronizar_goleadores,
        "interval", hours=1,
        id="sincronizar_goleadores"
    )

    # NUEVO: Resumen semanal los domingos a las 20:00 UTC
    scheduler.add_job(
        job_resumen_semanal,
        "cron", day_of_week="sun", hour=20, minute=0,
        id="resumen_semanal"
    )

    scheduler.start()
    logger.info("Scheduler iniciado con 7 jobs activos")
