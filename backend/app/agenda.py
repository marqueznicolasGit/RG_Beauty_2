"""Consultas de disponibilidad compartidas por la web pública y el panel."""
from datetime import date, datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import config, reglas
from .models import Cita, DiaBloqueado, HorarioAtencion


def ahora() -> datetime:
    return datetime.now(config.ZONA).replace(tzinfo=None)


def disponibilidad(db: Session, fecha: date, duracion_min: int, excluir_cita: int | None = None,
                   bloquear: bool = False) -> tuple[list, str]:
    """Devuelve (horas libres, motivo). Con bloquear=True usa SELECT ... FOR UPDATE:
    dos reservas simultáneas del mismo día de la semana se atienden una después de otra."""
    consulta = select(HorarioAtencion).where(HorarioAtencion.dia_semana == fecha.weekday(),
                                             HorarioAtencion.es_habil)
    if bloquear:
        consulta = consulta.with_for_update()
    rangos = [(h.hora_inicio, h.hora_fin) for h in db.scalars(consulta)]
    if db.scalar(select(DiaBloqueado.id_bloqueo).where(DiaBloqueado.fecha == fecha)):
        return [], "El local no atiende en esa fecha."
    if not rangos:
        return [], "El local no atiende ese día."

    ocupadas = select(Cita.hora_inicio, Cita.hora_fin).where(Cita.fecha_cita == fecha, Cita.estado != "Cancelada")
    if excluir_cita:
        ocupadas = ocupadas.where(Cita.id_cita != excluir_cita)
    libres = reglas.bloques_libres(fecha, rangos, db.execute(ocupadas).all(), duracion_min, ahora())
    return libres, "" if libres else "No existen horas disponibles para esa fecha."


def exigir_bloque_libre(db: Session, fecha, hora, duracion_min: int, excluir_cita: int | None = None):
    libres, _ = disponibilidad(db, fecha, duracion_min, excluir_cita, bloquear=True)
    if hora not in libres:
        raise HTTPException(409, "Ese horario ya no está disponible. Elige otro.")


def resumen_cita(cita: Cita) -> dict:
    return {
        "id_cita": cita.id_cita, "estado": cita.estado,
        "fecha": cita.fecha_cita.isoformat(),
        "hora": cita.hora_inicio.strftime("%H:%M"), "hora_fin": cita.hora_fin.strftime("%H:%M"),
        "id_servicio": cita.id_servicio, "servicio": cita.servicio.nombre,
        "id_cliente": cita.id_cliente, "nombre": cita.cliente.nombre, "apellido": cita.cliente.apellido,
        "telefono": cita.cliente.telefono, "correo": cita.cliente.correo,
    }
