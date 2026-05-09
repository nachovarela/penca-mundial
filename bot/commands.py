from db.supabase_client import (
    get_or_create_usuario,
    guardar_prediccion,
    get_tabla,
    get_proximos_partidos,
    get_partido_by_equipos,
    supabase
)
import re


def cmd_predecir(telefono: str, texto: str) -> str:
    """
    Formato: /predecir URU 2 - POR 1
    """
    patron = r'/predecir\s+(\w+)\s+(\d+)\s*[-vs]\s*(\w+)\s+(\d+)'
    match = re.search(patron, texto, re.IGNORECASE)

    if not match:
        return (
            "Formato incorrecto.\n"
            "Usa: /predecir LOCAL X - VISIT Y\n"
            "Ejemplo: /predecir URU 2 - BRA 1"
        )

    local, goles_l, visitante, goles_v = match.groups()
    goles_l, goles_v = int(goles_l), int(goles_v)

    partido = get_partido_by_equipos(local, visitante)
    if not partido:
        return f"No encontre el partido {local} vs {visitante} en los proximos fixtures."

    get_or_create_usuario(telefono)
    guardar_prediccion(telefono, partido["id"], goles_l, goles_v)

    return (
        f"Prediccion guardada!\n"
        f"  {partido['equipo_local']} {goles_l} - {goles_v} {partido['equipo_visitante']}\n"
        f"  Partido: {partido['fecha'][:10]}"
    )


def cmd_tabla(telefono: str) -> str:
    tabla = get_tabla()
    if not tabla:
        return "La tabla esta vacia aun. Carga tu primera prediccion!"

    lineas = ["TABLA DE LA PENCA\n"]
    medals = ["1.", "2.", "3."]
    for i, u in enumerate(tabla):
        pos = medals[i] if i < 3 else f"{i+1}."
        lineas.append(f"{pos} {u['nombre']} -- {u['puntos']} pts")
    return "\n".join(lineas)


def cmd_fixture(telefono: str) -> str:
    partidos = get_proximos_partidos()
    if not partidos:
        return "No hay proximos partidos cargados."

    lineas = ["PROXIMOS PARTIDOS\n"]
    for p in partidos:
        fecha = p["fecha"][:16].replace("T", " ")
        lineas.append(f"  {p['equipo_local']} vs {p['equipo_visitante']}")
        lineas.append(f"     {fecha}\n")
    return "\n".join(lineas)


def cmd_mispuntos(telefono: str) -> str:
    usuario = supabase.table("usuarios").select("*").eq("telefono", telefono).execute().data
    if not usuario:
        return "No estas registrado aun. Hace tu primera prediccion!"

    u = usuario[0]
    preds = supabase.table("predicciones") \
        .select("*, partidos(*)") \
        .eq("usuario_telefono", telefono) \
        .execute().data

    lineas = [f"{u['nombre']} -- {u['puntos']} puntos totales\n"]
    for p in preds[-5:]:  # ultimas 5
        partido = p.get("partidos", {})
        lineas.append(
            f"  {partido.get('equipo_local', '?')} {p['goles_local']} - "
            f"{p['goles_visitante']} {partido.get('equipo_visitante', '?')} "
            f"({p['puntos_obtenidos']} pts)"
        )
    return "\n".join(lineas)


def cmd_ayuda() -> str:
    return (
        "PENCA MUNDIAL 2026\n\n"
        "Comandos disponibles:\n\n"
        "/predecir LOCAL X - VISIT Y\n"
        "  Ej: /predecir URU 2 - BRA 1\n\n"
        "/tabla -- Ver puntajes\n\n"
        "/fixture -- Proximos partidos\n\n"
        "/mispuntos -- Tus predicciones\n\n"
        "O escribime en lenguaje natural!\n"
        "  Ej: 'Cuando juega Uruguay?'"
    )
