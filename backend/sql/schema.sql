-- Base de datos relacional de RG Beauty (Actividad 4.2 del informe)
CREATE TABLE IF NOT EXISTS rol (
    id_rol      SERIAL PRIMARY KEY,
    nombre_rol  VARCHAR(50) NOT NULL UNIQUE CHECK (nombre_rol IN ('Propietaria', 'Asistente')),
    descripcion VARCHAR(150)
);

CREATE TABLE IF NOT EXISTS usuario (
    id_usuario     SERIAL PRIMARY KEY,
    id_rol         INT NOT NULL REFERENCES rol (id_rol) ON DELETE RESTRICT,
    nombre         VARCHAR(100) NOT NULL,
    correo         VARCHAR(120) NOT NULL UNIQUE,
    password_hash  VARCHAR(255) NOT NULL,          -- nunca la contraseña en texto plano
    activo         BOOLEAN NOT NULL DEFAULT TRUE,
    fecha_creacion TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS cliente (
    id_cliente          SERIAL PRIMARY KEY,
    nombre              VARCHAR(80) NOT NULL,
    apellido            VARCHAR(80) NOT NULL,
    telefono            VARCHAR(20) NOT NULL UNIQUE,
    correo              VARCHAR(120) NOT NULL,
    consentimiento_datos BOOLEAN NOT NULL CHECK (consentimiento_datos),
    fecha_registro      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS servicio (
    id_servicio  SERIAL PRIMARY KEY,
    nombre       VARCHAR(100) NOT NULL,
    descripcion  TEXT NOT NULL DEFAULT '',
    precio       INT NOT NULL CHECK (precio >= 0),            -- 0 = "Consultar precio"
    duracion_min INT NOT NULL CHECK (duracion_min BETWEEN 10 AND 480),
    activo       BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS horario_atencion (
    id_horario  SERIAL PRIMARY KEY,
    dia_semana  INT NOT NULL CHECK (dia_semana BETWEEN 0 AND 6),  -- 0 = lunes ... 6 = domingo
    hora_inicio TIME NOT NULL,
    hora_fin    TIME NOT NULL,
    es_habil    BOOLEAN NOT NULL DEFAULT TRUE,
    CHECK (hora_fin > hora_inicio)
);

CREATE TABLE IF NOT EXISTS dia_bloqueado (
    id_bloqueo SERIAL PRIMARY KEY,
    id_usuario INT NOT NULL REFERENCES usuario (id_usuario) ON DELETE RESTRICT,
    fecha      DATE NOT NULL UNIQUE,
    motivo     VARCHAR(150) NOT NULL
);

CREATE TABLE IF NOT EXISTS cita (
    id_cita        SERIAL PRIMARY KEY,
    id_cliente     INT NOT NULL REFERENCES cliente (id_cliente) ON DELETE RESTRICT,
    id_servicio    INT NOT NULL REFERENCES servicio (id_servicio) ON DELETE RESTRICT,
    id_usuario_mod INT REFERENCES usuario (id_usuario) ON DELETE RESTRICT,
    fecha_cita     DATE NOT NULL,
    hora_inicio    TIME NOT NULL,
    hora_fin       TIME NOT NULL,
    estado         VARCHAR(20) NOT NULL DEFAULT 'Confirmada'
                   CHECK (estado IN ('Pendiente', 'Confirmada', 'Atendida', 'Cancelada')),
    fecha_creacion TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (hora_fin > hora_inicio),
    -- RNF-04: dos citas no canceladas nunca pueden cruzarse, ni siquiera parcialmente
    CONSTRAINT cita_sin_solape EXCLUDE USING gist (
        tsrange(fecha_cita + hora_inicio, fecha_cita + hora_fin) WITH &&
    ) WHERE (estado <> 'Cancelada')
);

CREATE INDEX IF NOT EXISTS ix_cita_fecha ON cita (fecha_cita);
