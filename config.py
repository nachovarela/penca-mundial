from dotenv import load_dotenv
import os

load_dotenv()

TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_WHATSAPP_FROM = os.getenv("TWILIO_WHATSAPP_FROM")
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
FOOTBALL_API_KEY = os.getenv("FOOTBALL_API_KEY")

# WhatsApp Business API - Content Templates (opcional)
# Configurar después de crear templates en Twilio Console
TWILIO_CONTENT_SID_RECORDATORIO = os.getenv("TWILIO_CONTENT_SID_RECORDATORIO")
TWILIO_CONTENT_SID_RESULTADO = os.getenv("TWILIO_CONTENT_SID_RESULTADO")
TWILIO_CONTENT_SID_RESUMEN = os.getenv("TWILIO_CONTENT_SID_RESUMEN")

# Fecha de inicio del Mundial 2026 (UTC) - después de esta fecha no se pueden
# modificar las predicciones de jugadores
FECHA_INICIO_TORNEO = os.getenv("FECHA_INICIO_TORNEO", "2026-06-11T00:00:00")
