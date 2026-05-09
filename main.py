from fastapi import FastAPI, Form, Response, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from twilio.twiml.messaging_response import MessagingResponse
from twilio.rest import Client
from bot.router import enrutar, es_comando
from scheduler.notifications import iniciar_scheduler
from services.football_api import sincronizar_partidos, sincronizar_goleadores
from config import TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_WHATSAPP_FROM
from contextlib import asynccontextmanager
import os

twilio_client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Al arrancar: sincronizar partidos e iniciar scheduler
    print("Iniciando servidor Penca Mundial 2026...")
    try:
        await sincronizar_partidos()
        print("Partidos sincronizados")
    except Exception as e:
        print(f"Error sincronizando partidos (continuando): {e}")

    try:
        await sincronizar_goleadores()
        print("Goleadores sincronizados")
    except Exception as e:
        print(f"Error sincronizando goleadores (continuando): {e}")

    iniciar_scheduler()
    yield
    print("Cerrando servidor...")


app = FastAPI(lifespan=lifespan, title="Penca Mundial 2026")

# CORS para permitir acceso desde cualquier origen (web app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def enviar_respuesta_async(telefono: str, mensaje: str):
    """Procesa mensaje con IA y envia respuesta via API de Twilio"""
    respuesta_texto = enrutar(telefono, mensaje)
    if len(respuesta_texto) > 1500:
        respuesta_texto = respuesta_texto[:1500] + "..."
    print(f"[BOT IA ASYNC] Enviando a {telefono}: {respuesta_texto[:200]}")
    try:
        twilio_client.messages.create(
            from_=TWILIO_WHATSAPP_FROM,
            to=telefono,
            body=respuesta_texto
        )
        print(f"[BOT IA ASYNC] Enviado OK")
    except Exception as e:
        print(f"[BOT IA ASYNC] Error enviando: {e}")


@app.post("/webhook")
async def webhook(
    From: str = Form(...),
    Body: str = Form(...),
    background_tasks: BackgroundTasks = None
):
    telefono = From
    mensaje = Body.strip()
    print(f"[{telefono}]: {mensaje}")

    if es_comando(mensaje):
        # Comandos: respuesta inmediata via TwiML
        respuesta_texto = enrutar(telefono, mensaje)
        if len(respuesta_texto) > 1500:
            respuesta_texto = respuesta_texto[:1500] + "..."
        resp = MessagingResponse()
        resp.message(respuesta_texto)
        return Response(content=str(resp), media_type="text/xml")
    else:
        # Bot IA: respuesta asincrona para evitar timeout de Twilio
        background_tasks.add_task(enviar_respuesta_async, telefono, mensaje)
        # Responder TwiML vacio para que Twilio no espere
        return Response(
            content='<?xml version="1.0" encoding="UTF-8"?><Response></Response>',
            media_type="text/xml"
        )


# ============ Web App ============

@app.get("/")
def serve_web():
    """Servir la web app como pagina principal"""
    web_path = os.path.join(os.path.dirname(__file__), "web", "index.html")
    if os.path.exists(web_path):
        return FileResponse(web_path)
    return {"status": "ok", "app": "Penca Mundial 2026"}


@app.get("/health")
def health():
    return {"status": "ok", "app": "Penca Mundial 2026"}


@app.get("/sync")
async def manual_sync():
    """Endpoint para sincronizar partidos manualmente"""
    result = await sincronizar_partidos()
    return {"status": "ok", "result": result}


@app.get("/sync/goleadores")
async def manual_sync_goleadores():
    """Endpoint para sincronizar goleadores manualmente"""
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
    """Registro con nombre, contraseña y teléfono"""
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
    """Login con nombre y contraseña"""
    result = login_usuario(req.nombre, req.password)
    return result


@app.post("/api/verify-phone")
def api_verify_phone(req: VerifyRequest):
    """Verificar teléfono con código de WhatsApp"""
    result = verificar_telefono(req.telefono, req.codigo)
    return result


@app.post("/api/resend-code")
def api_resend_code(req: ResendCodeRequest):
    """Reenviar código de verificación"""
    result = reenviar_codigo(req.telefono)
    return result
