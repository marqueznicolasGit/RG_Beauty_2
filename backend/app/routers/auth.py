"""Inicio y cierre de sesión."""
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import config, schemas, security
from ..database import get_db
from ..models import Usuario

router = APIRouter(prefix="/api/v1/auth", tags=["sesión"])


def usuario_dict(u: Usuario) -> dict:
    return {"id_usuario": u.id_usuario, "nombre": u.nombre, "correo": u.correo, "rol": u.rol.nombre_rol}


@router.post("/login")
def login(datos: schemas.LoginIn, response: Response, db: Session = Depends(get_db)):
    usuario = db.scalar(select(Usuario).where(Usuario.correo == datos.correo))
    correcta = security.verificar_password(datos.password,
                                           usuario.password_hash if usuario else security.HASH_FALSO)
    if not (usuario and correcta and usuario.activo):
        raise HTTPException(401, "Credenciales inválidas")
    token = security.crear_token(usuario.id_usuario)
    response.set_cookie(security.COOKIE, token, max_age=config.MINUTOS_SESION * 60,
                        httponly=True, secure=config.COOKIE_SECURE, samesite="strict")
    return {"access_token": token, "token_type": "bearer", "usuario": usuario_dict(usuario)}


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(security.COOKIE)
    return {"ok": True}


@router.get("/yo")
def yo(usuario: Usuario = Depends(security.usuario_actual)):
    return usuario_dict(usuario)
