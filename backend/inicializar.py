"""Ejecutar una vez:  python inicializar.py
Crea el archivo .env, la base de datos, las tablas, los datos iniciales y las cuentas."""
import getpass
import os
import secrets
from pathlib import Path

AQUI = Path(__file__).resolve().parent


def crear_env():
    destino = AQUI / ".env"
    if destino.exists():
        return
    clave = getpass.getpass("Contraseña del usuario 'postgres' (la que pusiste al instalar PostgreSQL): ")
    texto = (AQUI / ".env.example").read_text(encoding="utf-8")
    texto = texto.replace("DB_PASSWORD=cambia_esto", "DB_PASSWORD='" + clave.replace("\\", "\\\\").replace("'", "\\'") + "'")
    texto = texto.replace("SECRET_KEY=cambia_esto_por_una_clave_larga_y_aleatoria", "SECRET_KEY=" + secrets.token_hex(32))
    destino.write_text(texto, encoding="utf-8")
    print("Archivo .env creado.")


def pedir_clave(quien, variable):
    from app.schemas import _clave_fuerte
    while True:
        clave = os.getenv(variable) or getpass.getpass(f"Contraseña nueva para {quien} (mín. 8, letras y números): ")
        try:
            return _clave_fuerte(clave)
        except ValueError as error:
            if os.getenv(variable):
                raise
            print(error)


def main():
    crear_env()

    import psycopg
    from psycopg import sql
    from sqlalchemy import select

    from app import config, security
    from app.database import Sesion
    from app.models import HorarioAtencion, Rol, Servicio, Usuario

    datos = dict(host=config.DB_HOST, port=config.DB_PORT, user=config.DB_USER, password=config.DB_PASSWORD)
    with psycopg.connect(dbname="postgres", autocommit=True, **datos) as con:
        if not con.execute("SELECT 1 FROM pg_database WHERE datname = %s", [config.DB_NAME]).fetchone():
            con.execute(sql.SQL("CREATE DATABASE {} ENCODING 'UTF8' TEMPLATE template0").format(
                sql.Identifier(config.DB_NAME)))
            print(f"Base de datos '{config.DB_NAME}' creada.")

    with psycopg.connect(dbname=config.DB_NAME, **datos) as con:
        con.execute((AQUI / "sql" / "schema.sql").read_text(encoding="utf-8"))
    print("Tablas listas.")

    with Sesion() as db:
        roles = {r.nombre_rol: r for r in db.scalars(select(Rol))}
        for nombre, descripcion in [("Propietaria", "Acceso total al panel"), ("Asistente", "Gestión de la agenda")]:
            if nombre not in roles:
                roles[nombre] = Rol(nombre_rol=nombre, descripcion=descripcion)
                db.add(roles[nombre])

        if not db.scalar(select(HorarioAtencion.id_horario).limit(1)):
            from datetime import time
            for dia in range(6):  # lunes a sábado
                db.add(HorarioAtencion(dia_semana=dia, hora_inicio=time(9), hora_fin=time(13)))
                db.add(HorarioAtencion(dia_semana=dia, hora_inicio=time(14), hora_fin=time(18)))

        if not db.scalar(select(Servicio.id_servicio).limit(1)):
            # Los cuatro servicios que ya mostraba reservas.html. Precio 0 = "Consultar precio".
            for nombre, minutos in [("Corte de cabello", 45), ("Coloración", 120),
                                    ("Limpieza facial", 60), ("Tratamiento capilar", 90)]:
                db.add(Servicio(nombre=nombre, descripcion="", precio=0, duracion_min=minutos))

        for correo, nombre, rol, variable in [
            ("admin@rgbeauty.cl", "Propietaria", "Propietaria", "CLAVE_PROPIETARIA"),
            ("asistente@rgbeauty.cl", "Asistente", "Asistente", "CLAVE_ASISTENTE"),
        ]:
            if not db.scalar(select(Usuario.id_usuario).where(Usuario.correo == correo)):
                clave = pedir_clave(correo, variable)
                db.add(Usuario(rol=roles[rol], nombre=nombre, correo=correo,
                               password_hash=security.hash_password(clave)))
        db.commit()
    print("\nListo. Ahora ejecuta:  uvicorn app.main:app --reload")


if __name__ == "__main__":
    main()
