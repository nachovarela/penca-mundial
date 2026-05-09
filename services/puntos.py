from db.supabase_client import supabase


def calcular_resultado(gl: int, gv: int) -> str:
    if gl > gv:
        return "local"
    if gv > gl:
        return "visitante"
    return "empate"


def calcular_puntos(pred_l: int, pred_v: int, real_l: int, real_v: int) -> int:
    """
    Sistema de puntos:
    - 3 pts: resultado exacto
    - 1 pt:  ganador correcto (o empate correcto sin goles exactos)
    - 0 pts: fallo
    """
    if pred_l == real_l and pred_v == real_v:
        return 3  # Resultado exacto

    if calcular_resultado(pred_l, pred_v) == calcular_resultado(real_l, real_v):
        return 1  # Ganador correcto

    return 0


def procesar_partido_terminado(partido_id: int):
    """
    Cuando un partido termina, calcula puntos para todas las
    predicciones de ese partido y actualiza la tabla.
    """
    partido = supabase.table("partidos") \
        .select("*").eq("id", partido_id).execute().data
    if not partido:
        return

    p = partido[0]
    if not p["jugado"] or p["goles_local"] is None:
        return

    predicciones = supabase.table("predicciones") \
        .select("*") \
        .eq("partido_id", partido_id) \
        .execute().data

    for pred in predicciones:
        puntos = calcular_puntos(
            pred["goles_local"], pred["goles_visitante"],
            p["goles_local"], p["goles_visitante"]
        )

        # Actualizar puntos en la prediccion
        supabase.table("predicciones") \
            .update({"puntos_obtenidos": puntos}) \
            .eq("id", pred["id"]) \
            .execute()

        # Sumar puntos al usuario
        if puntos > 0:
            usuario = supabase.table("usuarios") \
                .select("puntos") \
                .eq("telefono", pred["usuario_telefono"]) \
                .execute().data[0]

            supabase.table("usuarios") \
                .update({"puntos": usuario["puntos"] + puntos}) \
                .eq("telefono", pred["usuario_telefono"]) \
                .execute()

    print(f"Puntos procesados para partido {partido_id}")
