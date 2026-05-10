from fastapi import FastAPI, Form, Response, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from twilio.twiml.messaging_response import MessagingResponse
from bot.router import enrutar, es_comando
from scheduler.notifications import iniciar_scheduler
from services.football_api import sincronizar_partidos, sincronizar_goleadores
from services.whatsapp import enviar_mensaje
from contextlib import asynccontextmanager
import logging
import os

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s"
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Iniciando servidor Penca Mundial 2026...")
    try:
        await sincronizar_partidos()
        logger.info("Partidos sincronizados")
    except Exception as e:
        logger.error(f"Error sincronizando partidos (continuando): {e}")

    try:
        await sincronizar_goleadores()
        logger.info("Goleadores sincronizados")
    except Exception as e:
        logger.error(f"Error sincronizando goleadores (continuando): {e}")

    iniciar_scheduler()
    yield
    logger.info("Cerrando servidor...")


app = FastAPI(lifespan=lifespan, title="Penca Mundial 2026")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def procesar_y_enviar(telefono: str, mensaje: str):
    """Procesa mensaje y envía respuesta via Twilio API (para background tasks)"""
    try:
        respuesta = enrutar(telefono, mensaje)
        if len(respuesta) > 1600:
            respuesta = respuesta[:1597] + "..."
        enviar_mensaje(telefono, respuesta)
        logger.info(f"[ASYNC] Enviado a {telefono}: {respuesta[:100]}")
    except Exception as e:
        logger.error(f"[ASYNC] Error procesando para {telefono}: {e}")


@app.post("/webhook")
async def webhook(
    From: str = Form(...),
    Body: str = Form(...),
    background_tasks: BackgroundTasks = None
):
    telefono = From
    mensaje = Body.strip()
    logger.info(f"[MSG] {telefono}: {mensaje}")

    if es_comando(mensaje):
        # Comandos rápidos: respuesta inmediata via TwiML
        respuesta = enrutar(telefono, mensaje)
        if len(respuesta) > 1600:
            respuesta = respuesta[:1597] + "..."
        resp = MessagingResponse()
        resp.message(respuesta)
        return Response(content=str(resp), media_type="text/xml")
    else:
        # Bot IA y otros: respuesta async para evitar timeout de Twilio
        background_tasks.add_task(procesar_y_enviar, telefono, mensaje)
        return Response(
            content='<?xml version="1.0" encoding="UTF-8"?><Response></Response>',
            media_type="text/xml"
        )


# ============ Web App ============

@app.get("/")
def serve_web():
    web_path = os.path.join(os.path.dirname(__file__), "web", "index.html")
    if os.path.exists(web_path):
        return FileResponse(web_path)
    return {"status": "ok", "app": "Penca Mundial 2026"}


@app.get("/health")
def health():
    return {"status": "ok", "app": "Penca Mundial 2026"}


@app.get("/sync")
async def manual_sync():
    result = await sincronizar_partidos()
    return {"status": "ok", "result": result}


@app.get("/sync/goleadores")
async def manual_sync_goleadores():
    result = await sincronizar_goleadores()
    return {"status": "ok", "result": result}


# ============ Auth API ============

from pydantic import BaseModel
from services.auth import registrar_usuario, login_usuario, verificar_telefono, reenviar_codigo


class RegisterRequest(BaseModel):
    nombre: str
    password: str
    telefono: str


class LoginRequest(BaseModel):
    nombre: str
    password: str


class VerifyRequest(BaseModel):
    telefono: str
    codigo: str


class ResendCodeRequest(BaseModel):
    telefono: str


@app.post("/api/register")
def api_register(req: RegisterRequest):
    if len(req.nombre.strip()) < 2:
        return {"error": "El nombre debe tener al menos 2 caracteres"}
    if len(req.password) < 4:
        return {"error": "La contraseña debe tener al menos 4 caracteres"}
    if len(req.telefono.replace('+', '').replace(' ', '').replace('-', '')) < 8:
        return {"error": "Ingresa un numero de telefono valido"}

    result = registrar_usuario(req.nombre, req.password, req.telefono)
    return result


@app.post("/api/login")
def api_login(req: LoginRequest):
    result = login_usuario(req.nombre, req.password)
    return result


@app.post("/api/verify-phone")
def api_verify_phone(req: VerifyRequest):
    result = verificar_telefono(req.telefono, req.codigo)
    return result


@app.post("/api/resend-code")
def api_resend_code(req: ResendCodeRequest):
    result = reenviar_codigo(req.telefono)
    return result


# ============ Admin: Resultados del torneo ============

class ResultadoTorneoRequest(BaseModel):
    categoria: str  # 'goleador', 'asistidor', 'golero_menos_vencido', 'mejor_jugador'
    jugador: str
    detalle: str = None


@app.post("/api/admin/resultado-torneo")
def api_cargar_resultado_torneo(req: ResultadoTorneoRequest):
    """Carga un resultado del torneo (goleador, asistidor, etc.). Uso admin."""
    categorias_validas = ["goleador", "asistidor", "golero_menos_vencido", "mejor_jugador"]
    if req.categoria not in categorias_validas:
        return {"error": f"Categoria invalida. Opciones: {categorias_validas}"}

    from db.supabase_client import supabase
    supabase.table("resultados_torneo").upsert({
        "categoria": req.categoria,
        "jugador": req.jugador.strip(),
        "detalle": req.detalle,
    }).execute()
    return {"status": "ok", "categoria": req.categoria, "jugador": req.jugador}


@app.post("/api/admin/procesar-jugadores")
def api_procesar_predicciones_jugadores():
    """Procesa las predicciones de jugadores y asigna puntos. Uso admin al final del torneo."""
    from services.puntos import procesar_predicciones_jugadores
    procesar_predicciones_jugadores()
    return {"status": "ok", "message": "Predicciones de jugadores procesadas"}
