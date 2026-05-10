from db.supabase_client import supabase

# Constantes de puntaje
PUNTOS_EXACTO = 8            # Resultado exacto (ganador o empate)
PUNTOS_GANADOR_DIFF = 5      # Ganador correcto + diferencia de goles
PUNTOS_EMPATE_NO_EXACTO = 4  # Empate correcto sin goles exactos
PUNTOS_SOLO_GANADOR = 3      # Solo ganador correcto
PUNTOS_JUGADOR = 15          # Acertar predicción de jugador

# Valores que indican "exacto" para stats
PUNTOS_EXACTOS = {PUNTOS_EXACTO}  # set de valores que cuentan como exacto


def es_exacto(pts: int) -> bool:
    return pts == PUNTOS_EXACTO


def es_acierto(pts: int) -> bool:
    """Acertó algo (ganador, empate, diferencia) pero no exacto"""
    return pts in (PUNTOS_GANADOR_DIFF, PUNTOS_EMPATE_NO_EXACTO, PUNTOS_SOLO_GANADOR)


def descripcion_puntos(pts: int) -> str:
    """Descripción textual del puntaje obtenido"""
    if pts == PUNTOS_EXACTO:
        return "EXACTO!"
    elif pts == PUNTOS_GANADOR_DIFF:
        return "Ganador + diferencia"
    elif pts == PUNTOS_EMPATE_NO_EXACTO:
        return "Empate OK"
    elif pts == PUNTOS_SOLO_GANADOR:
        return "Ganador OK"
    return "X"


def calcular_resultado(gl: int, gv: int) -> str:
    if gl > gv:
        return "local"
    if gv > gl:
        return "visitante"
    return "empate"


def calcular_puntos(pred_l: int, pred_v: int, real_l: int, real_v: int) -> int:
    """
    Sistema de puntos:
    - 8 pts: resultado exacto (ganador o empate)
    - 5 pts: ganador correcto + diferencia de goles correcta
    - 4 pts: empate correcto (sin goles exactos)
    - 3 pts: solo ganador correcto
    - 0 pts: fallo
    """
    # Resultado exacto: ambos marcadores coinciden
    if pred_l == real_l and pred_v == real_v:
        return 8

    pred_res = calcular_resultado(pred_l, pred_v)
    real_res = calcular_resultado(real_l, real_v)

    # Si no acertó ni el resultado general, 0 puntos
    if pred_res != real_res:
        return 0

    # Empate correcto pero no exacto
    if real_res == "empate":
        return 4

    # Ganador correcto: verificar si acertó la diferencia de goles
    diff_pred = pred_l - pred_v
    diff_real = real_l - real_v
    if diff_pred == diff_real:
        return 5  # Ganador + diferencia correcta

    return 3  # Solo ganador correcto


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


def procesar_predicciones_jugadores():
    """
    Cuando se cargan los resultados del torneo (goleador, asistidor, etc.),
    calcula puntos para las predicciones de jugadores.
    Se ejecuta manualmente al final del mundial.
    """
    from db.supabase_client import get_resultados_torneo, get_todas_predicciones_jugadores

    resultados = get_resultados_torneo()
    if not resultados:
        print("No hay resultados del torneo cargados")
        return

    # Crear mapa de resultados: categoria -> jugador
    resultados_map = {r["categoria"]: r["jugador"].strip().lower() for r in resultados}

    predicciones = get_todas_predicciones_jugadores()
    categorias = ["goleador", "asistidor", "golero_menos_vencido", "mejor_jugador"]

    for pred in predicciones:
        puntos_ganados = 0
        for cat in categorias:
            pred_valor = (pred.get(cat) or "").strip().lower()
            real_valor = resultados_map.get(cat, "")
            if pred_valor and real_valor and pred_valor == real_valor:
                puntos_ganados += PUNTOS_JUGADOR

        if puntos_ganados > 0:
            usuario = supabase.table("usuarios") \
                .select("puntos") \
                .eq("telefono", pred["usuario_telefono"]) \
                .execute().data[0]

            supabase.table("usuarios") \
                .update({"puntos": usuario["puntos"] + puntos_ganados}) \
                .eq("telefono", pred["usuario_telefono"]) \
                .execute()

            print(f"  {pred['usuario_telefono']}: +{puntos_ganados} pts por predicciones de jugadores")

    print(f"Predicciones de jugadores procesadas para {len(predicciones)} usuarios")
