"""Reglas de la agenda. No usa base de datos, así se puede probar por separado."""
from datetime import date, datetime, time, timedelta

PASO_MINUTOS = 30
DIAS_MAXIMOS = 365  # hasta cuándo se puede reservar

CAMBIOS_PERMITIDOS = {
    "Pendiente": {"Confirmada", "Cancelada"},
    "Confirmada": {"Pendiente", "Atendida", "Cancelada"},
    "Atendida": set(),
    "Cancelada": set(),
}


def a_minutos(hora: time) -> int:
    return hora.hour * 60 + hora.minute


def a_hora(minutos: int) -> time:
    return time(minutos // 60, minutos % 60)


def sumar_minutos(hora: time, minutos: int) -> time:
    return a_hora(a_minutos(hora) + minutos)


def bloques_libres(fecha: date, rangos, ocupados, duracion_min: int, ahora: datetime) -> list[time]:
    """rangos y ocupados son listas de (hora_inicio, hora_fin). Devuelve las horas de inicio libres."""
    if fecha < ahora.date() or fecha > ahora.date() + timedelta(days=DIAS_MAXIMOS):
        return []
    libres = []
    for inicio_rango, fin_rango in sorted(rangos):
        inicio = a_minutos(inicio_rango)
        while inicio + duracion_min <= a_minutos(fin_rango):
            fin = inicio + duracion_min
            cruza = any(inicio < a_minutos(f) and fin > a_minutos(i) for i, f in ocupados)
            pasado = fecha == ahora.date() and inicio <= a_minutos(ahora.time())
            if not cruza and not pasado:
                libres.append(a_hora(inicio))
            inicio += PASO_MINUTOS
    return libres
