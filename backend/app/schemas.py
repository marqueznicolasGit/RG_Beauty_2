"""Validación estricta de todo lo que llega al servidor (Actividad 5.2)."""
from datetime import date, time
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

Nombre = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80,
                                          pattern=r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ' .\-]+$")]
Correo = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=120,
                                          pattern=r"^[^@\s<>'\"]+@[^@\s<>'\"]+\.[^@\s<>'\"]+$")]
Telefono = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\+569\d{8}$")]
Texto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100, pattern=r"^[^<>]+$")]


class Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _clave_fuerte(clave: str) -> str:
    if (len(clave) < 8 or len(clave.encode()) > 72
            or not any(c.isalpha() for c in clave) or not any(c.isdigit() for c in clave)):
        raise ValueError("La contraseña debe tener entre 8 y 72 caracteres, con letras y números.")
    return clave


class ReservaIn(Estricto):
    id_servicio: int = Field(gt=0)
    fecha: date
    hora_inicio: time
    nombre: Nombre
    apellido: Nombre
    telefono: Telefono
    correo: Correo
    consentimiento: Literal[True]


class LoginIn(Estricto):
    correo: Correo
    password: str = Field(min_length=1, max_length=72)


class EstadoIn(Estricto):
    estado: Literal["Pendiente", "Confirmada", "Atendida", "Cancelada"]
    motivo: str = Field(default="", max_length=200)


class ReprogramarIn(Estricto):
    fecha: date
    hora_inicio: time
    motivo: str = Field(default="", max_length=200)


class ServicioIn(Estricto):
    nombre: Texto
    descripcion: str = Field(default="", max_length=500)
    precio: int = Field(ge=0, le=10_000_000)
    duracion_min: int = Field(ge=10, le=480)
    activo: bool = True


class Rango(Estricto):
    inicio: time
    fin: time


class HorarioIn(Estricto):
    es_habil: bool
    rangos: list[Rango] = Field(min_length=1, max_length=2)

    @field_validator("rangos")
    @classmethod
    def sin_cruces(cls, rangos):
        anterior = None
        for r in sorted(rangos, key=lambda x: x.inicio):
            if r.fin <= r.inicio or (anterior and r.inicio < anterior):
                raise ValueError("Los horarios deben terminar después de empezar y no cruzarse.")
            anterior = r.fin
        return rangos


class BloqueoIn(Estricto):
    fecha: date
    motivo: Texto


class AsistenteIn(Estricto):
    nombre: Nombre
    correo: Correo
    password: str

    _clave = field_validator("password")(_clave_fuerte)


class AsistenteCambioIn(Estricto):
    activo: bool | None = None
    password: str | None = None

    @field_validator("password")
    @classmethod
    def clave(cls, v):
        return None if v is None else _clave_fuerte(v)
