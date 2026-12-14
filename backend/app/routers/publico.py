"""Rutas sin sesión: catálogo, disponibilidad y registro de reserva."""
import calendar
from datetime import date

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import agenda, registro, reglas, schemas
from ..database import get_db
from ..models import Cita, Cliente, DiaBloqueado, HorarioAtencion, Servicio

router = APIRouter(prefix="/api/v1", tags=["público"])


def servicio_dict(s: Servicio) -> dict:
    return {"id_servicio": s.id_servicio, "nombre": s.nombre, "descripcion": s.descripcion,
            "precio": s.precio, "duracion_min": s.duracion_min, "activo": s.activo}


def servicio_activo(db: Session, id_servicio: int) -> Servicio:
    servicio = db.get(Servicio, id_servicio)
    if not servicio or not servicio.activo:
        raise HTTPException(404, "El servicio no está disponible.")
    return servicio


@router.get("/servicios")
def servicios(db: Session = Depends(get_db)):
    return [servicio_dict(s) for s in db.scalars(
        select(Servicio).where(Servicio.activo).order_by(Servicio.nombre))]


@router.get("/calendario")
def calendario(anio: int = Query(ge=2000, le=2100), mes: int = Query(ge=1, le=12), db: Session = Depends(get_db)):
    """Fechas del mes en que no hay atención (se muestran deshabilitadas)."""
    habiles = set(db.scalars(select(HorarioAtencion.dia_semana).where(HorarioAtencion.es_habil)))
    bloqueadas = set(db.scalars(select(DiaBloqueado.fecha)))
    fechas = [date(anio, mes, d) for d in range(1, calendar.monthrange(anio, mes)[1] + 1)]
    return {"inhabiles": [f.isoformat() for f in fechas if f.weekday() not in habiles or f in bloqueadas]}


@router.get("/disponibilidad")
def disponibilidad(id_servicio: int, fecha: date, response: Response, db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"  # acción correctiva del caso TC-07
    servicio = servicio_activo(db, id_servicio)
    libres, motivo = agenda.disponibilidad(db, fecha, servicio.duracion_min)
    return {"fecha": fecha.isoformat(), "horas": [h.strftime("%H:%M") for h in libres], "mensaje": motivo}


@router.post("/reservas", status_code=201)
def reservar(datos: schemas.ReservaIn, request: Request, tareas: BackgroundTasks, db: Session = Depends(get_db)):
    servicio = servicio_activo(db, datos.id_servicio)
    agenda.exigir_bloque_libre(db, datos.fecha, datos.hora_inicio, servicio.duracion_min)

    # Los datos de un cliente ya registrado no se sobrescriben desde la web pública
    cliente = db.scalar(select(Cliente).where(Cliente.telefono == datos.telefono))
    if not cliente:
        cliente = Cliente(nombre=datos.nombre, apellido=datos.apellido, telefono=datos.telefono,
                          correo=datos.correo, consentimiento_datos=True)
    cita = Cita(cliente=cliente, servicio=servicio, fecha_cita=datos.fecha, hora_inicio=datos.hora_inicio,
                hora_fin=reglas.sumar_minutos(datos.hora_inicio, servicio.duracion_min), estado="Confirmada")
    db.add(cita)
    db.commit()

    info = agenda.resumen_cita(cita)
    tareas.add_task(registro.auditar, cita.id_cita, "CREACION", {"rol": "Cliente"},
                    {"estado_anterior": None, "estado_nuevo": "Confirmada"}, request.client.host)
    tareas.add_task(registro.notificar, "CONFIRMACION_RESERVA", info)
    # El comprobante usa lo que escribió la persona, nunca datos guardados de otro cliente
    return {"id_cita": cita.id_cita, "estado": cita.estado, "servicio": servicio.nombre,
            "precio": servicio.precio, "fecha": info["fecha"], "hora": info["hora"],
            "hora_fin": info["hora_fin"], "nombre": datos.nombre, "apellido": datos.apellido}
