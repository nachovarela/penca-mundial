import bcrypt
import random
import string
from datetime import datetime, timedelta, timezone
from db.supabase_client import supabase
from twilio.rest import Client
from config import TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_WHATSAPP_FROM

twilio_client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)


def hash_password(password: str) -> str:
    """Hashea una contraseña con bcrypt"""
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')


def verify_password(password: str, hashed: str) -> bool:
    """Verifica una contraseña contra su hash"""
    return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))


def generar_codigo() -> str:
    """Genera un código de verificación de 6 dígitos"""
    return ''.join(random.choices(string.digits, k=6))


def registrar_usuario(nombre: str, password: str, telefono: str) -> dict:
    """
    Registra un usuario nuevo con nombre, contraseña y teléfono.
    Retorna el usuario creado o error.
    """
    tel_formatted = f"whatsapp:+{telefono.replace('+', '').replace(' ', '').replace('-', '')}"

    # Verificar si ya existe un usuario con ese nombre
    existing_nombre = supabase.table("usuarios") \
        .select("*").ilike("nombre", nombre.strip()).execute().data
    if existing_nombre and existing_nombre[0].get("password_hash"):
        return {"error": "Ya existe un usuario con ese nombre. Intenta iniciar sesion."}

    # Verificar si ya existe un usuario con ese teléfono
    existing_tel = supabase.table("usuarios") \
        .select("*").eq("telefono", tel_formatted).execute().data

    codigo = generar_codigo()
    codigo_expira = (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat()
    pwd_hash = hash_password(password)

    if existing_tel:
        # El usuario ya existe por WhatsApp — vincular con password
        user = existing_tel[0]
        supabase.table("usuarios").update({
            "nombre": nombre.strip(),
            "password_hash": pwd_hash,
            "codigo_verificacion": codigo,
            "codigo_expira": codigo_expira,
            "verificado": False,
        }).eq("telefono", tel_formatted).execute()
        user["nombre"] = nombre.strip()
    elif existing_nombre:
        # Existe por nombre pero sin password (creado desde WhatsApp sin formato)
        user = existing_nombre[0]
        supabase.table("usuarios").update({
            "telefono": tel_formatted,
            "password_hash": pwd_hash,
            "codigo_verificacion": codigo,
            "codigo_expira": codigo_expira,
            "verificado": False,
        }).eq("id", user["id"]).execute()
    else:
        # Usuario completamente nuevo
        result = supabase.table("usuarios").insert({
            "telefono": tel_formatted,
            "nombre": nombre.strip(),
            "password_hash": pwd_hash,
            "puntos": 0,
            "codigo_verificacion": codigo,
            "codigo_expira": codigo_expira,
            "verificado": False,
        }).select().single().execute()
        user = result.data

    # Enviar código por WhatsApp
    try:
        twilio_client.messages.create(
            from_=TWILIO_WHATSAPP_FROM,
            to=tel_formatted,
            body=f"Tu codigo de verificacion para la Penca Mundial 2026 es: {codigo}\n\nExpira en 10 minutos."
        )
    except Exception as e:
        print(f"Error enviando codigo a {tel_formatted}: {e}")
        return {"error": f"No se pudo enviar el codigo al telefono. Verifica el numero. ({e})"}

    return {
        "ok": True,
        "mensaje": "Codigo de verificacion enviado por WhatsApp",
        "telefono": tel_formatted
    }


def verificar_telefono(telefono: str, codigo: str) -> dict:
    """Verifica el código enviado por WhatsApp"""
    tel_formatted = telefono if telefono.startswith("whatsapp:") else f"whatsapp:+{telefono.replace('+', '').replace(' ', '')}"

    result = supabase.table("usuarios") \
        .select("*").eq("telefono", tel_formatted).execute().data

    if not result:
        return {"error": "Usuario no encontrado"}

    user = result[0]

    # Verificar código
    if user.get("codigo_verificacion") != codigo:
        return {"error": "Codigo incorrecto"}

    # Verificar expiración
    expira = user.get("codigo_expira")
    if expira:
        try:
            exp_dt = datetime.fromisoformat(expira.replace('Z', '+00:00'))
            if datetime.now(timezone.utc) > exp_dt:
                return {"error": "El codigo expiro. Solicita uno nuevo."}
        except:
            pass

    # Marcar como verificado
    supabase.table("usuarios").update({
        "verificado": True,
        "codigo_verificacion": None,
        "codigo_expira": None,
    }).eq("telefono", tel_formatted).execute()

    # Retornar usuario actualizado
    updated = supabase.table("usuarios") \
        .select("id, telefono, nombre, puntos, verificado") \
        .eq("telefono", tel_formatted).execute().data[0]

    return {"ok": True, "usuario": updated}


def login_usuario(nombre: str, password: str) -> dict:
    """Login con nombre y contraseña"""
    result = supabase.table("usuarios") \
        .select("*").ilike("nombre", nombre.strip()).execute().data

    if not result:
        return {"error": "Usuario no encontrado. Registrate primero."}

    user = result[0]

    if not user.get("password_hash"):
        return {"error": "Este usuario no tiene contraseña. Registrate desde la web."}

    if not verify_password(password, user["password_hash"]):
        return {"error": "Contraseña incorrecta"}

    if not user.get("verificado"):
        return {
            "error": "Telefono no verificado",
            "necesita_verificacion": True,
            "telefono": user["telefono"]
        }

    # Retornar datos del usuario (sin password_hash)
    return {
        "ok": True,
        "usuario": {
            "id": user["id"],
            "telefono": user["telefono"],
            "nombre": user["nombre"],
            "puntos": user["puntos"],
            "verificado": user["verificado"],
        }
    }


def reenviar_codigo(telefono: str) -> dict:
    """Reenvía un nuevo código de verificación"""
    tel_formatted = telefono if telefono.startswith("whatsapp:") else f"whatsapp:+{telefono.replace('+', '').replace(' ', '')}"

    result = supabase.table("usuarios") \
        .select("*").eq("telefono", tel_formatted).execute().data

    if not result:
        return {"error": "Usuario no encontrado"}

    codigo = generar_codigo()
    codigo_expira = (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat()

    supabase.table("usuarios").update({
        "codigo_verificacion": codigo,
        "codigo_expira": codigo_expira,
    }).eq("telefono", tel_formatted).execute()

    try:
        twilio_client.messages.create(
            from_=TWILIO_WHATSAPP_FROM,
            to=tel_formatted,
            body=f"Tu nuevo codigo de verificacion para la Penca Mundial 2026 es: {codigo}\n\nExpira en 10 minutos."
        )
    except Exception as e:
        return {"error": f"No se pudo enviar el codigo: {e}"}

    return {"ok": True, "mensaje": "Nuevo codigo enviado por WhatsApp"}
