"""Punto de entrada para levantar el servidor:  uvicorn app.main:app --reload   (desde la carpeta backend)"""
from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import config, registro, security
from .database import get_db, mongo
from .routers import admin, auth, publico

if len(config.SECRET_KEY) < 32:
    raise RuntimeError("Falta SECRET_KEY en backend/.env (mínimo 32 caracteres). Ejecuta: python inicializar.py")

app = FastAPI(title="RG Beauty - Citas y reservas")
app.add_middleware(CORSMiddleware, allow_origins=[config.CORS_ORIGIN], allow_credentials=True,
                   allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                   allow_headers=["Content-Type", "Authorization"])
app.include_router(publico.router)
app.include_router(auth.router)
app.include_router(admin.router)

try:
    mongo.logs_auditoria.create_index("id_cita")
    mongo.notificaciones_whatsapp.create_index("id_cita")
except Exception:
    registro.errores_log.exception("MongoDB no responde; el sistema sigue funcionando sin él.")


# ---------- Errores: mensajes genéricos, el detalle solo en el log del servidor ----------
@app.exception_handler(RequestValidationError)
async def datos_invalidos(request: Request, error: RequestValidationError):
    campos = sorted({str(e["loc"][1]) for e in error.errors() if len(e["loc"]) > 1})
    return JSONResponse({"detail": "Revisa los datos ingresados.", "campos": campos}, status_code=422)


@app.exception_handler(IntegrityError)
async def conflicto(request: Request, error: IntegrityError):
    registro.errores_log.warning("Conflicto de integridad: %s", error.orig)
    return JSONResponse({"detail": "Ese horario o dato ya fue registrado. Inténtalo nuevamente."}, status_code=409)


@app.exception_handler(Exception)
async def error_interno(request: Request, error: Exception):
    registro.errores_log.error("Error en %s", request.url.path, exc_info=error)
    return JSONResponse({"detail": "Error interno al procesar la solicitud."}, status_code=500)


# ---------- Sitio web: solo se publican estas páginas y carpetas (nunca backend/) ----------
PAGINAS = {"index.html", "nosotros.html", "servicios.html", "productos.html", "tips.html",
           "reservas.html", "Login.html"}
app.mount("/css", StaticFiles(directory=config.FRONTEND / "css"))
app.mount("/JS", StaticFiles(directory=config.FRONTEND / "JS"))


@app.get("/admin/panel", include_in_schema=False)
def panel(request: Request, db: Session = Depends(get_db)):
    if not security.usuario_de_la_peticion(request, db):
        return RedirectResponse("/Login.html")
    return FileResponse(config.FRONTEND / "admin.html", headers={"Cache-Control": "no-store"})


@app.get("/", include_in_schema=False)
def inicio():
    return FileResponse(config.FRONTEND / "index.html")


@app.get("/{pagina}", include_in_schema=False)
def pagina_publica(pagina: str):
    if pagina not in PAGINAS:
        return JSONResponse({"detail": "Página no encontrada."}, status_code=404)
    return FileResponse(config.FRONTEND / pagina)
