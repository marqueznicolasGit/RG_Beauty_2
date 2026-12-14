"""Lee la configuración desde el archivo .env (los secretos no van en el código)."""
import os
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

BACKEND = Path(__file__).resolve().parent.parent
FRONTEND = BACKEND.parent
load_dotenv(BACKEND / ".env")

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "rgbeauty")

MONGO_URL = os.getenv("MONGO_URL", "mongodb://localhost:27017")
MONGO_DB = os.getenv("MONGO_DB", "rgbeauty")

SECRET_KEY = os.getenv("SECRET_KEY", "")
MINUTOS_SESION = 60
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"
CORS_ORIGIN = os.getenv("CORS_ORIGIN", "http://127.0.0.1:8000")

WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN", "")
WHATSAPP_PHONE_ID = os.getenv("WHATSAPP_PHONE_ID", "")
WHATSAPP_PLANTILLA = os.getenv("WHATSAPP_PLANTILLA", "")

ZONA = ZoneInfo("America/Santiago")
