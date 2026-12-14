"""Panel administrativo. Toda ruta exige sesión; las de configuración, además, ser Propietaria."""
from datetime import date

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from .. import agenda, registro, reglas, schemas, security
from ..database import get_db
from ..models import Cita, Cliente, DiaBloqueado, HorarioAtencion, Rol, Servicio, Usuario
from .publico import servicio_dict

router = APIRouter(prefix="/api/v1/admin", tags=["panel"], dependencies=[Depends(security.usuario_actual)])
propietaria = [Depends(security.solo_propietaria)]


def quien(u: Usuario) -> dict:
    return {"id_usuario": u.id_usuario, "rol": u.rol.nombre_rol, "nombre": u.nombre}


def buscar_cita(db: Session, id_cita: int, bloquear: bool = False) -> Cita:
    consulta = select(Cita).where(Cita.id_cita == id_cita)
    if bloquear:
        consulta = consulta.with_for_update(of=Cita)
    cita = db.scalar(consulta)
    if not cita:
        raise HTTPException(404, "La cita no existe.")
    return cita


def duracion(cita: Cita) -> int:
    return reglas.a_minutos(cita.hora_fin) - reglas.a_minutos(cita.hora_inicio)


# ---------- Citas (Propietaria y Asistente) ----------
@router.get("/citas")
def citas(desde: date, hasta: date, estado: str | None = None, db: Session = Depends(get_db)):
    consulta = select(Cita).where(Cita.fecha_cita.between(desde, hasta))
    if estado:
        consulta = consulta.where(Cita.estado == estado)
    return [agenda.resumen_cita(c) for c in db.scalars(consulta.order_by(Cita.fecha_cita, Cita.hora_inicio))]


@router.get("/citas/{id_cita}")
def detalle(id_cita: int, db: Session = Depends(get_db)):
    """Une los datos de PostgreSQL con el historial de MongoDB (Actividad 4.4)."""
    return {**agenda.resumen_cita(buscar_cita(db, id_cita)), "historial": registro.historial(id_cita)}


@router.get("/citas/{id_cita}/disponibilidad")
def horas_para_reprogramar(id_cita: int, fecha: date, db: Session = Depends(get_db)):
    cita = buscar_cita(db, id_cita)
    libres, motivo = agenda.disponibilidad(db, fecha, duracion(cita), excluir_cita=id_cita)
    return {"horas": [h.strftime("%H:%M") for h in libres], "mensaje": motivo}


@router.patch("/citas/{id_cita}/estado")
def cambiar_estado(id_cita: int, datos: schemas.EstadoIn, request: Request, tareas: BackgroundTasks,
                   db: Session = Depends(get_db), usuario: Usuario = Depends(security.usuario_actual)):
    cita = buscar_cita(db, id_cita, bloquear=True)
    anterior = cita.estado
    if datos.estado not in reglas.CAMBIOS_PERMITIDOS[anterior]:
        raise HTTPException(409, f"Una cita {anterior} no puede pasar a {datos.estado}.")
    cita.estado = datos.estado
    cita.id_usuario_mod = usuario.id_usuario
    db.commit()
    tareas.add_task(registro.auditar, id_cita, "CAMBIO_ESTADO", quien(usuario),
                    {"estado_anterior": anterior, "estado_nuevo": datos.estado, "motivo": datos.motivo},
                    request.client.host)
    if datos.estado in ("Confirmada", "Cancelada"):
        evento = "CONFIRMACION_RESERVA" if datos.estado == "Confirmada" else "CANCELACION"
        tareas.add_task(registro.notificar, evento, agenda.resumen_cita(cita))
    return agenda.resumen_cita(cita)


@router.patch("/citas/{id_cita}/reprogramar")
def reprogramar(id_cita: int, datos: schemas.ReprogramarIn, request: Request, tareas: BackgroundTasks,
                db: Session = Depends(get_db), usuario: Usuario = Depends(security.usuario_actual)):
    cita = buscar_cita(db, id_cita, bloquear=True)
    if cita.estado not in ("Pendiente", "Confirmada"):
        raise HTTPException(409, f"Una cita {cita.estado} no se puede reprogramar.")
    minutos = duracion(cita)
    agenda.exigir_bloque_libre(db, datos.fecha, datos.hora_inicio, minutos, excluir_cita=id_cita)
    antes = f"{cita.fecha_cita} {cita.hora_inicio:%H:%M}"
    cita.fecha_cita, cita.hora_inicio = datos.fecha, datos.hora_inicio
    cita.hora_fin = reglas.sumar_minutos(datos.hora_inicio, minutos)
    cita.id_usuario_mod = usuario.id_usuario
    db.commit()
    tareas.add_task(registro.auditar, id_cita, "REPROGRAMACION", quien(usuario),
                    {"antes": antes, "despues": f"{datos.fecha} {datos.hora_inicio:%H:%M}", "motivo": datos.motivo},
                    request.client.host)
    tareas.add_task(registro.notificar, "REPROGRAMACION", agenda.resumen_cita(cita))
    return agenda.resumen_cita(cita)


# ---------- Servicios (solo Propietaria; nunca se borran, se desactivan) ----------
@router.get("/servicios", dependencies=propietaria)
def servicios(db: Session = Depends(get_db)):
    return [servicio_dict(s) for s in db.scalars(select(Servicio).order_by(Servicio.nombre))]


@router.post("/servicios", status_code=201, dependencies=propietaria)
def crear_servicio(datos: schemas.ServicioIn, db: Session = Depends(get_db)):
    servicio = Servicio(**datos.model_dump())
    db.add(servicio)
    db.commit()
    return servicio_dict(servicio)


@router.put("/servicios/{id_servicio}", dependencies=propietaria)
def editar_servicio(id_servicio: int, datos: schemas.ServicioIn, db: Session = Depends(get_db)):
    servicio = db.get(Servicio, id_servicio)
    if not servicio:
        raise HTTPException(404, "El servicio no existe.")
    for campo, valor in datos.model_dump().items():
        setattr(servicio, campo, valor)
    db.commit()
    return servicio_dict(servicio)


# ---------- Horarios y días inhábiles (solo Propietaria) ----------
@router.get("/horarios", dependencies=propietaria)
def horarios(db: Session = Depends(get_db)):
    filas = db.scalars(select(HorarioAtencion).order_by(HorarioAtencion.dia_semana, HorarioAtencion.hora_inicio)).all()
    return [{"dia_semana": d,
             "es_habil": any(f.es_habil for f in filas if f.dia_semana == d),
             "rangos": [{"inicio": f.hora_inicio.strftime("%H:%M"), "fin": f.hora_fin.strftime("%H:%M")}
                        for f in filas if f.dia_semana == d]} for d in range(7)]


@router.put("/horarios/{dia}", dependencies=propietaria)
def guardar_horario(dia: int, datos: schemas.HorarioIn, db: Session = Depends(get_db)):
    if not 0 <= dia <= 6:
        raise HTTPException(404, "Día no válido.")
    db.execute(delete(HorarioAtencion).where(HorarioAtencion.dia_semana == dia))
    db.add_all(HorarioAtencion(dia_semana=dia, hora_inicio=r.inicio, hora_fin=r.fin, es_habil=datos.es_habil)
               for r in datos.rangos)
    db.commit()
    return {"ok": True}


@router.get("/bloqueos", dependencies=propietaria)
def bloqueos(db: Session = Depends(get_db)):
    consulta = select(DiaBloqueado).where(DiaBloqueado.fecha >= agenda.ahora().date()).order_by(DiaBloqueado.fecha)
    return [{"id_bloqueo": b.id_bloqueo, "fecha": b.fecha.isoformat(), "motivo": b.motivo}
            for b in db.scalars(consulta)]


@router.post("/bloqueos", status_code=201)
def bloquear_dia(datos: schemas.BloqueoIn, db: Session = Depends(get_db),
                 usuario: Usuario = Depends(security.solo_propietaria)):
    if db.scalar(select(DiaBloqueado.id_bloqueo).where(DiaBloqueado.fecha == datos.fecha)):
        raise HTTPException(409, "Ese día ya está bloqueado.")
    db.add(DiaBloqueado(id_usuario=usuario.id_usuario, fecha=datos.fecha, motivo=datos.motivo))
    pendientes = db.scalar(select(func.count()).select_from(Cita).where(
        Cita.fecha_cita == datos.fecha, Cita.estado.in_(["Pendiente", "Confirmada"])))
    db.commit()
    return {"citas_afectadas": pendientes}  # no se cancelan solas: la propietaria decide


@router.delete("/bloqueos/{id_bloqueo}", dependencies=propietaria)
def desbloquear_dia(id_bloqueo: int, db: Session = Depends(get_db)):
    db.execute(delete(DiaBloqueado).where(DiaBloqueado.id_bloqueo == id_bloqueo))
    db.commit()
    return {"ok": True}


# ---------- Clientes, historial y resumen (solo Propietaria) ----------
@router.get("/clientes", dependencies=propietaria)
def clientes(buscar: str = "", db: Session = Depends(get_db)):
    consulta = select(Cliente).order_by(Cliente.nombre, Cliente.apellido).limit(200)
    if buscar:
        consulta = consulta.where(or_(*[campo.icontains(buscar, autoescape=True) for campo in
                                        (Cliente.nombre, Cliente.apellido, Cliente.telefono, Cliente.correo)]))
    return [{"id_cliente": c.id_cliente, "nombre": c.nombre, "apellido": c.apellido,
             "telefono": c.telefono, "correo": c.correo} for c in db.scalars(consulta)]


@router.get("/clientes/{id_cliente}/historial", dependencies=propietaria)
def historial_cliente(id_cliente: int, db: Session = Depends(get_db)):
    consulta = select(Cita).where(Cita.id_cliente == id_cliente).order_by(Cita.fecha_cita.desc(), Cita.hora_inicio.desc())
    return [agenda.resumen_cita(c) for c in db.scalars(consulta)]


@router.get("/reportes", dependencies=propietaria)
def reporte(desde: date, hasta: date, db: Session = Depends(get_db)):
    filas = dict(db.execute(select(Cita.estado, func.count()).where(Cita.fecha_cita.between(desde, hasta))
                            .group_by(Cita.estado)).all())
    return {"agendadas": sum(filas.values()), "atendidas": filas.get("Atendida", 0),
            "canceladas": filas.get("Cancelada", 0)}


# ---------- Cuenta de la asistente (solo Propietaria) ----------
def asistente_dict(u: Usuario) -> dict:
    return {"id_usuario": u.id_usuario, "nombre": u.nombre, "correo": u.correo, "activo": u.activo}


@router.get("/asistentes", dependencies=propietaria)
def asistentes(db: Session = Depends(get_db)):
    consulta = select(Usuario).join(Rol).where(Rol.nombre_rol == "Asistente").order_by(Usuario.nombre)
    return [asistente_dict(u) for u in db.scalars(consulta)]


@router.post("/asistentes", status_code=201, dependencies=propietaria)
def crear_asistente(datos: schemas.AsistenteIn, db: Session = Depends(get_db)):
    if db.scalar(select(Usuario.id_usuario).where(Usuario.correo == datos.correo)):
        raise HTTPException(409, "Ese correo ya tiene una cuenta.")
    rol = db.scalar(select(Rol).where(Rol.nombre_rol == "Asistente"))
    usuario = Usuario(rol=rol, nombre=datos.nombre, correo=datos.correo,
                      password_hash=security.hash_password(datos.password))
    db.add(usuario)
    db.commit()
    return asistente_dict(usuario)


@router.patch("/asistentes/{id_usuario}", dependencies=propietaria)
def cambiar_asistente(id_usuario: int, datos: schemas.AsistenteCambioIn, db: Session = Depends(get_db)):
    usuario = db.get(Usuario, id_usuario)
    if not usuario or usuario.rol.nombre_rol != "Asistente":
        raise HTTPException(404, "La asistente no existe.")
    if datos.activo is not None:
        usuario.activo = datos.activo
    if datos.password:
        usuario.password_hash = security.hash_password(datos.password)
    db.commit()
    return asistente_dict(usuario)
