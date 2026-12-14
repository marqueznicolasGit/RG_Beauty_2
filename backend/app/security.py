"""Contraseñas con bcrypt, sesiones con JWT y control de acceso por rol (RBAC)."""
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from . import config
from .database import get_db
from .models import Usuario

COOKIE = "rg_sesion"


def hash_password(clave: str) -> str:
    return bcrypt.hashpw(clave.encode(), bcrypt.gensalt()).decode()


def verificar_password(clave: str, hash_guardado: str) -> bool:
    try:
        return bcrypt.checkpw(clave.encode(), hash_guardado.encode())
    except ValueError:
        return False


# Se usa cuando el correo no existe, para que la respuesta tarde lo mismo
HASH_FALSO = hash_password("clave-inexistente-1")


def crear_token(id_usuario: int) -> str:
    expira = datetime.now(timezone.utc) + timedelta(minutes=config.MINUTOS_SESION)
    return jwt.encode({"sub": str(id_usuario), "exp": expira}, config.SECRET_KEY, algorithm="HS256")


def usuario_de_la_peticion(request: Request, db: Session) -> Usuario | None:
    cabecera = request.headers.get("Authorization", "")
    token = cabecera[7:] if cabecera.startswith("Bearer ") else request.cookies.get(COOKIE)
    if not token:
        return None
    try:
        datos = jwt.decode(token, config.SECRET_KEY, algorithms=["HS256"], options={"require": ["exp", "sub"]})
    except jwt.PyJWTError:
        return None
    usuario = db.get(Usuario, int(datos["sub"]))
    return usuario if usuario and usuario.activo else None


def usuario_actual(request: Request, db: Session = Depends(get_db)) -> Usuario:
    usuario = usuario_de_la_peticion(request, db)
    if not usuario:
        raise HTTPException(401, "Debes iniciar sesión.")
    return usuario


def solo_propietaria(usuario: Usuario = Depends(usuario_actual)) -> Usuario:
    if usuario.rol.nombre_rol != "Propietaria":
        raise HTTPException(403, "Permisos insuficientes.")
    return usuario
