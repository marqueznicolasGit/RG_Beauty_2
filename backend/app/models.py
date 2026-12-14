"""Modelos SQLAlchemy. Reflejan las tablas de sql/schema.sql."""
from datetime import date, datetime, time

from sqlalchemy import DateTime, ForeignKey, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Rol(Base):
    __tablename__ = "rol"
    id_rol: Mapped[int] = mapped_column(primary_key=True)
    nombre_rol: Mapped[str]
    descripcion: Mapped[str | None]


class Usuario(Base):
    __tablename__ = "usuario"
    id_usuario: Mapped[int] = mapped_column(primary_key=True)
    id_rol: Mapped[int] = mapped_column(ForeignKey("rol.id_rol"))
    nombre: Mapped[str]
    correo: Mapped[str]
    password_hash: Mapped[str]
    activo: Mapped[bool] = mapped_column(default=True)
    fecha_creacion: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    rol: Mapped[Rol] = relationship(lazy="joined")


class Cliente(Base):
    __tablename__ = "cliente"
    id_cliente: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str]
    apellido: Mapped[str]
    telefono: Mapped[str]
    correo: Mapped[str]
    consentimiento_datos: Mapped[bool]
    fecha_registro: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Servicio(Base):
    __tablename__ = "servicio"
    id_servicio: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str]
    descripcion: Mapped[str] = mapped_column(default="")
    precio: Mapped[int]
    duracion_min: Mapped[int]
    activo: Mapped[bool] = mapped_column(default=True)


class HorarioAtencion(Base):
    __tablename__ = "horario_atencion"
    id_horario: Mapped[int] = mapped_column(primary_key=True)
    dia_semana: Mapped[int]
    hora_inicio: Mapped[time]
    hora_fin: Mapped[time]
    es_habil: Mapped[bool] = mapped_column(default=True)


class DiaBloqueado(Base):
    __tablename__ = "dia_bloqueado"
    id_bloqueo: Mapped[int] = mapped_column(primary_key=True)
    id_usuario: Mapped[int] = mapped_column(ForeignKey("usuario.id_usuario"))
    fecha: Mapped[date]
    motivo: Mapped[str]


class Cita(Base):
    __tablename__ = "cita"
    id_cita: Mapped[int] = mapped_column(primary_key=True)
    id_cliente: Mapped[int] = mapped_column(ForeignKey("cliente.id_cliente"))
    id_servicio: Mapped[int] = mapped_column(ForeignKey("servicio.id_servicio"))
    id_usuario_mod: Mapped[int | None] = mapped_column(ForeignKey("usuario.id_usuario"))
    fecha_cita: Mapped[date]
    hora_inicio: Mapped[time]
    hora_fin: Mapped[time]
    estado: Mapped[str] = mapped_column(default="Confirmada")
    fecha_creacion: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    cliente: Mapped[Cliente] = relationship(lazy="joined")
    servicio: Mapped[Servicio] = relationship(lazy="joined")
