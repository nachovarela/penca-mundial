from db.supabase_client import (
    get_or_create_usuario,
    guardar_prediccion,
    get_tabla,
    get_proximos_partidos,
    get_partido_by_equipos,
    get_resultados_recientes,
    get_goleadores,
    get_prediccion_jugadores,
    guardar_prediccion_jugadores,
    supabase
)
from bot.conversation import get_state, set_state, clear_state
from config import FECHA_INICIO_TORNEO
from datetime import datetime, timezone
import re


def cmd_predecir(telefono: str, texto: str) -> str:
    """
    Formato directo: /predecir URU 2 - POR 1
    """
    patron = r'/predecir\s+(\w+)\s+(\d+)\s*[-vs]\s*(\w+)\s+(\d+)'
    match = re.search(patron, texto, re.IGNORECASE)

    if not match:
        return (
            "Formato incorrecto.\n"
            "Usa: /predecir LOCAL X - VISIT Y\n"
            "Ejemplo: /predecir URU 2 - BRA 1\n\n"
            "O escribe 'predecir' para el menu interactivo."
        )

    local, goles_l, visitante, goles_v = match.groups()
    goles_l, goles_v = int(goles_l), int(goles_v)

    partido = get_partido_by_equipos(local, visitante)
    if not partido:
        return f"No encontre el partido {local} vs {visitante} en los proximos fixtures."

    get_or_create_usuario(telefono)
    guardar_prediccion(telefono, partido["id"], goles_l, goles_v)

    return (
        f"PREDICCION GUARDADA\n\n"
        f"  {partido['equipo_local']} {goles_l} - {goles_v} {partido['equipo_visitante']}\n"
        f"  Partido: {partido['fecha'][:16].replace('T', ' ')} UTC\n\n"
        f"Suerte! Te aviso cuando termine."
    )


def cmd_predecir_interactivo(telefono: str, mensaje: str, state) -> str:
    """
    Flujo interactivo de predicción en pasos:
    1. Mostrar lista de partidos disponibles
    2. Usuario elige partido (por número)
    3. Usuario envía resultado (ej: 2-1)
    """
    msg = mensaje.strip()

    # PASO 1: Mostrar partidos disponibles
    if state is None:
        partidos = get_proximos_partidos(10)
        if not partidos:
            return "No hay partidos disponibles para predecir en este momento."

        # Verificar predicciones existentes del usuario
        preds_existentes = supabase.table("predicciones") \
            .select("partido_id, goles_local, goles_visitante") \
            .eq("usuario_telefono", telefono) \
            .execute().data
        preds_map = {p["partido_id"]: p for p in preds_existentes}

        lineas = ["CARGAR PREDICCION\n", "Elige el partido:\n"]
        for i, p in enumerate(partidos, 1):
            fecha = p["fecha"][5:16].replace("T", " ")
            pred = preds_map.get(p["id"])
            pred_txt = f" [ya: {pred['goles_local']}-{pred['goles_visitante']}]" if pred else ""
            lineas.append(f"  {i}. {p['equipo_local']} vs {p['equipo_visitante']}")
            lineas.append(f"     {fecha}{pred_txt}")

        lineas.append("\nResponde con el numero del partido")
        lineas.append("(o 'cancelar' para salir)")

        # Guardar estado con los partidos
        set_state(telefono, "predecir", "elegir_partido", partidos=partidos)
        get_or_create_usuario(telefono)
        return "\n".join(lineas)

    # PASO 2: Usuario eligió un partido
    if state.step == "elegir_partido":
        partidos = state.data.get("partidos", [])

        if not msg.isdigit():
            return "Responde con el numero del partido (ej: 1, 2, 3...)"

        idx = int(msg) - 1
        if idx < 0 or idx >= len(partidos):
            return f"Numero invalido. Elige entre 1 y {len(partidos)}"

        partido = partidos[idx]
        state.advance("ingresar_resultado", partido=partido)

        return (
            f"Elegiste: {partido['equipo_local']} vs {partido['equipo_visitante']}\n\n"
            f"Ahora envia tu prediccion como:\n"
            f"  goles local - goles visitante\n\n"
            f"Ejemplo: 2-1\n"
            f"(o 'cancelar' para volver)"
        )

    # PASO 3: Usuario envía el resultado
    if state.step == "ingresar_resultado":
        partido = state.data.get("partido")
        if not partido:
            clear_state(telefono)
            return "Error interno. Intenta de nuevo escribiendo 'predecir'."

        # Parsear resultado: "2-1", "2 - 1", "2 1"
        match = re.match(r'(\d+)\s*[-\s]\s*(\d+)', msg)
        if not match:
            return (
                "Formato incorrecto. Envia como: 2-1\n"
                f"({partido['equipo_local']} goles - {partido['equipo_visitante']} goles)\n\n"
                "O 'cancelar' para salir"
            )

        goles_l, goles_v = int(match.group(1)), int(match.group(2))

        if goles_l > 20 or goles_v > 20:
            return "Esos goles parecen demasiados... intenta de nuevo."

        guardar_prediccion(telefono, partido["id"], goles_l, goles_v)
        clear_state(telefono)

        return (
            f"PREDICCION GUARDADA\n\n"
            f"  {partido['equipo_local']} {goles_l} - {goles_v} {partido['equipo_visitante']}\n"
            f"  Fecha: {partido['fecha'][:16].replace('T', ' ')} UTC\n\n"
            f"Suerte! Te aviso cuando termine.\n\n"
            f"Escribe 'predecir' para cargar otra."
        )

    # Estado desconocido
    clear_state(telefono)
    return "Algo salio mal. Escribe 'predecir' para empezar de nuevo."


def cmd_tabla(telefono: str) -> str:
    tabla = get_tabla()
    if not tabla:
        return "La tabla esta vacia aun. Carga tu primera prediccion!"

    # Encontrar posición del usuario
    mi_posicion = None
    for i, u in enumerate(tabla):
        # Buscar por teléfono si el usuario está en la tabla
        pass

    lineas = ["TABLA DE LA PENCA\n"]
    medals = ["1.", "2.", "3."]
    for i, u in enumerate(tabla):
        pos = medals[i] if i < 3 else f"{i+1}."
        lineas.append(f"{pos} {u['nombre']} -- {u['puntos']} pts")

    lineas.append(f"\n{len(tabla)} participantes en total")
    return "\n".join(lineas)


def cmd_fixture(telefono: str) -> str:
    partidos = get_proximos_partidos(8)
    if not partidos:
        return "No hay proximos partidos cargados."

    # Agrupar por día
    lineas = ["PROXIMOS PARTIDOS\n"]
    dia_actual = None
    for p in partidos:
        dia = p["fecha"][:10]
        if dia != dia_actual:
            dia_actual = dia
            lineas.append(f"\n  {dia}:")
        hora = p["fecha"][11:16]
        grupo = f" ({p.get('grupo', '')})" if p.get("grupo") else ""
        lineas.append(f"    {p['equipo_local']} vs {p['equipo_visitante']} - {hora} UTC{grupo}")

    lineas.append("\nEscribe 'predecir' para cargar predicciones")
    return "\n".join(lineas)


def cmd_mispuntos(telefono: str) -> str:
    usuario = supabase.table("usuarios").select("*").eq("telefono", telefono).execute().data
    if not usuario:
        return "No estas registrado aun. Hace tu primera prediccion!"

    u = usuario[0]
    preds = supabase.table("predicciones") \
        .select("*, partidos(*)") \
        .eq("usuario_telefono", telefono) \
        .order("created_at", desc=True) \
        .execute().data

    # Stats
    total_preds = len(preds)
    from services.puntos import es_exacto, es_acierto
    exactos = sum(1 for p in preds if es_exacto(p.get("puntos_obtenidos", 0)))
    aciertos = sum(1 for p in preds if es_acierto(p.get("puntos_obtenidos", 0)))
    fallos = sum(1 for p in preds if p.get("puntos_obtenidos") == 0 and p.get("partidos", {}).get("jugado"))

    # Posición en tabla
    tabla = get_tabla()
    posicion = next((i+1 for i, t in enumerate(tabla) if t["nombre"] == u["nombre"]), "?")

    lineas = [
        f"TUS STATS - {u['nombre']}\n",
        f"  Puntos: {u['puntos']} (puesto {posicion}/{len(tabla)})",
        f"  Predicciones: {total_preds}",
        f"  Exactos: {exactos} | Aciertos: {aciertos} | Fallos: {fallos}",
    ]

    jugadas_count = sum(1 for p in preds if p.get("partidos", {}).get("jugado"))
    if jugadas_count > 0:
        from services.puntos import PUNTOS_EXACTO
        total_pts = sum(p.get("puntos_obtenidos", 0) for p in preds)
        efectividad = round(total_pts / (jugadas_count * PUNTOS_EXACTO) * 100)
        lineas.append(f"  Efectividad: {efectividad}%")

    # Últimas 5 predicciones
    jugadas = [p for p in preds if p.get("partidos", {}).get("jugado")][:5]
    if jugadas:
        lineas.append("\nUltimas predicciones:")
        for p in jugadas:
            partido = p.get("partidos", {})
            resultado = f"{partido.get('goles_local', '?')}-{partido.get('goles_visitante', '?')}"
            pred = f"{p['goles_local']}-{p['goles_visitante']}"
            pts = p.get("puntos_obtenidos", 0)
            from services.puntos import descripcion_puntos
            emoji = descripcion_puntos(pts)
            lineas.append(
                f"  {partido.get('equipo_local', '?')} {resultado} "
                f"(vos: {pred}) {emoji}"
            )

    # Predicciones pendientes
    pendientes = [p for p in preds if not p.get("partidos", {}).get("jugado")]
    if pendientes:
        lineas.append(f"\n{len(pendientes)} predicciones pendientes")

    # Predicciones de jugadores
    pred_jug = get_prediccion_jugadores(telefono)
    if pred_jug:
        cargadas = sum(1 for k, _ in CATEGORIAS_JUGADORES if pred_jug.get(k))
        lineas.append(f"\nPredicciones jugadores: {cargadas}/{len(CATEGORIAS_JUGADORES)}")
    elif not _torneo_ya_empezo():
        lineas.append("\nNo cargaste predicciones de jugadores!")
        lineas.append("Escribe 'jugadores' para cargarlas (15 pts c/u)")

    return "\n".join(lineas)


def cmd_goleadores() -> str:
    """Muestra tabla de goleadores del mundial"""
    goleadores = get_goleadores(10)
    if not goleadores:
        return "No hay datos de goleadores aun."

    lineas = ["GOLEADORES DEL MUNDIAL\n"]
    for i, g in enumerate(goleadores, 1):
        asist = f" ({g.get('assists', 0)} asist)" if g.get('assists', 0) > 0 else ""
        lineas.append(f"  {i}. {g['player_name']} ({g['team']}) - {g['goals']} goles{asist}")

    return "\n".join(lineas)


def cmd_resultados() -> str:
    """Muestra últimos resultados"""
    resultados = get_resultados_recientes(8)
    if not resultados:
        return "No hay resultados aun."

    lineas = ["ULTIMOS RESULTADOS\n"]
    for r in resultados:
        fecha = r["fecha"][:10]
        grupo = f" ({r.get('grupo', '')})" if r.get("grupo") else ""
        lineas.append(
            f"  {r['equipo_local']} {r['goles_local']} - "
            f"{r['goles_visitante']} {r['equipo_visitante']}{grupo}"
        )

    return "\n".join(lineas)


def _torneo_ya_empezo() -> bool:
    """Verifica si el torneo ya comenzó"""
    try:
        inicio = datetime.fromisoformat(FECHA_INICIO_TORNEO)
        if inicio.tzinfo is None:
            inicio = inicio.replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) >= inicio
    except Exception:
        return False


CATEGORIAS_JUGADORES = [
    ("goleador", "Maximo goleador"),
    ("asistidor", "Maximo asistidor"),
    ("golero_menos_vencido", "Golero menos vencido"),
    ("mejor_jugador", "Mejor jugador (Balon de Oro)"),
]


def cmd_jugadores_interactivo(telefono: str, mensaje: str, state) -> str:
    """
    Flujo interactivo para predicciones de jugadores del torneo.
    Pasos:
    1. Mostrar categorías y predicciones actuales
    2. Usuario elige categoría
    3. Usuario escribe nombre del jugador
    4. Confirmar y preguntar si quiere cargar otra
    """
    msg = mensaje.strip()

    # Verificar si el torneo ya empezó
    if _torneo_ya_empezo():
        clear_state(telefono)
        pred = get_prediccion_jugadores(telefono)
        if pred:
            lineas = ["PREDICCIONES DE JUGADORES\n",
                       "El torneo ya empezo, no se pueden modificar.\n",
                       "Tus predicciones:"]
            for key, label in CATEGORIAS_JUGADORES:
                valor = pred.get(key) or "Sin cargar"
                lineas.append(f"  {label}: {valor}")
            return "\n".join(lineas)
        return "El torneo ya empezo, no se pueden cargar predicciones de jugadores."

    # PASO 1: Mostrar categorías
    if state is None:
        get_or_create_usuario(telefono)
        pred = get_prediccion_jugadores(telefono)

        lineas = [
            "PREDICCIONES DE JUGADORES\n",
            "Carga tus predicciones para el torneo.",
            "15 pts por cada acierto!\n",
            "Elige la categoria:\n",
        ]
        for i, (key, label) in enumerate(CATEGORIAS_JUGADORES, 1):
            actual = pred.get(key) if pred else None
            actual_txt = f" [actual: {actual}]" if actual else ""
            lineas.append(f"  {i}. {label}{actual_txt}")

        lineas.append("\nResponde con el numero de la categoria")
        lineas.append("(o 'cancelar' para salir)")

        set_state(telefono, "jugadores", "elegir_categoria")
        return "\n".join(lineas)

    # PASO 2: Usuario eligió categoría
    if state.step == "elegir_categoria":
        if not msg.isdigit():
            return "Responde con el numero de la categoria (1-4)"

        idx = int(msg) - 1
        if idx < 0 or idx >= len(CATEGORIAS_JUGADORES):
            return f"Numero invalido. Elige entre 1 y {len(CATEGORIAS_JUGADORES)}"

        key, label = CATEGORIAS_JUGADORES[idx]
        state.advance("ingresar_jugador", categoria_key=key, categoria_label=label)

        pred = get_prediccion_jugadores(telefono)
        actual = pred.get(key) if pred else None
        actual_txt = f"\nTu prediccion actual: {actual}" if actual else ""

        return (
            f"Categoria: {label}\n"
            f"{actual_txt}\n"
            f"Escribe el nombre del jugador:\n"
            f"(o 'cancelar' para volver)"
        )

    # PASO 3: Usuario escribe nombre del jugador
    if state.step == "ingresar_jugador":
        key = state.data.get("categoria_key")
        label = state.data.get("categoria_label")

        if not key:
            clear_state(telefono)
            return "Error interno. Escribe 'jugadores' para empezar de nuevo."

        nombre_jugador = msg.strip()
        if len(nombre_jugador) < 2:
            return "Nombre muy corto. Escribe el nombre completo del jugador."
        if len(nombre_jugador) > 100:
            return "Nombre muy largo. Intenta de nuevo."

        # Guardar predicción
        guardar_prediccion_jugadores(telefono, **{key: nombre_jugador})
        clear_state(telefono)

        return (
            f"PREDICCION GUARDADA\n\n"
            f"  {label}: {nombre_jugador}\n\n"
            f"Escribe 'jugadores' para cargar otra categoria\n"
            f"o 'mis jugadores' para ver todas tus predicciones."
        )

    # Estado desconocido
    clear_state(telefono)
    return "Algo salio mal. Escribe 'jugadores' para empezar de nuevo."


def cmd_mis_jugadores(telefono: str) -> str:
    """Muestra las predicciones de jugadores del usuario"""
    pred = get_prediccion_jugadores(telefono)
    if not pred:
        if _torneo_ya_empezo():
            return "No cargaste predicciones de jugadores antes del torneo."
        return (
            "No tenes predicciones de jugadores aun.\n"
            "Escribe 'jugadores' para cargarlas!"
        )

    lineas = ["TUS PREDICCIONES DE JUGADORES\n"]
    completas = 0
    for key, label in CATEGORIAS_JUGADORES:
        valor = pred.get(key)
        if valor:
            lineas.append(f"  {label}: {valor}")
            completas += 1
        else:
            lineas.append(f"  {label}: Sin cargar")

    if completas < len(CATEGORIAS_JUGADORES) and not _torneo_ya_empezo():
        faltantes = len(CATEGORIAS_JUGADORES) - completas
        lineas.append(f"\nTe faltan {faltantes} predicciones!")
        lineas.append("Escribe 'jugadores' para completarlas")
    elif completas == len(CATEGORIAS_JUGADORES):
        lineas.append("\nTenes todas las predicciones cargadas!")

    if _torneo_ya_empezo():
        lineas.append("\n(No se pueden modificar, el torneo ya empezo)")

    return "\n".join(lineas)


def cmd_ayuda() -> str:
    return (
        "PENCA MUNDIAL 2026\n\n"
        "Comandos:\n\n"
        "predecir -- Menu para cargar predicciones\n"
        "/predecir URU 2 - BRA 1 -- Carga directa\n"
        "jugadores -- Predecir goleador, asistidor, etc.\n"
        "mis jugadores -- Ver tus predicciones de jugadores\n"
        "tabla -- Ver ranking\n"
        "fixture -- Proximos partidos\n"
        "resultados -- Ultimos resultados\n"
        "mispuntos -- Tus stats y predicciones\n"
        "goleadores -- Artilleros del mundial\n\n"
        "Sistema de puntos:\n"
        "  Exacto: 8 pts\n"
        "  Ganador + diferencia: 5 pts\n"
        "  Empate correcto: 4 pts\n"
        "  Solo ganador: 3 pts\n"
        "  Prediccion jugador: 15 pts c/u\n\n"
        "O escribime lo que quieras!\n"
        "Ej: 'Cuando juega Uruguay?'"
    )
