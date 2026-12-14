"""Prueba de punta a punta contra el servidor encendido:  python prueba_sistema.py
Cubre los casos TC-01, 02, 03, 05, 06, 07, 09, 10, 11 y 12 del informe
(TC-04 día bloqueado y TC-08 servicio desactivado se revisan a mano en el panel). Crea una reserva de prueba y la deja Cancelada."""
import getpass
import json
import os
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

BASE = os.getenv("BASE", "http://127.0.0.1:8000")
fallos = 0


def pedir(metodo, ruta, cuerpo=None, token=None):
    cabeceras = {"Content-Type": "application/json"}
    if token:
        cabeceras["Authorization"] = f"Bearer {token}"
    peticion = urllib.request.Request(BASE + ruta, json.dumps(cuerpo).encode() if cuerpo else None,
                                      cabeceras, method=metodo)
    try:
        with urllib.request.urlopen(peticion, timeout=15) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


def comprobar(nombre, condicion):
    global fallos
    fallos += not condicion
    print(("OK    " if condicion else "FALLA ") + nombre)


clave_p = os.getenv("CLAVE_PROPIETARIA") or getpass.getpass("Contraseña de admin@rgbeauty.cl: ")
clave_a = os.getenv("CLAVE_ASISTENTE") or getpass.getpass("Contraseña de asistente@rgbeauty.cl: ")

codigo, sesion = pedir("POST", "/api/v1/auth/login", {"correo": "admin@rgbeauty.cl", "password": clave_p})
comprobar("TC-01 inicio de sesión correcto", codigo == 200)
if codigo != 200:
    sys.exit("No se puede continuar sin iniciar sesión.")
admin = sesion["access_token"]
comprobar("TC-02 contraseña errónea da 401",
          pedir("POST", "/api/v1/auth/login", {"correo": "admin@rgbeauty.cl", "password": "Incorrecta1"})[0] == 401)

_, servicios = pedir("GET", "/api/v1/servicios")
if not servicios:
    sys.exit("No hay servicios activos: crea uno en el panel.")
servicio = servicios[0]
horas, fecha, ruta = [], "", ""
for dias in range(7, 40):
    fecha = (date.today() + timedelta(days=dias)).isoformat()
    ruta = f"/api/v1/disponibilidad?id_servicio={servicio['id_servicio']}&fecha={fecha}"
    horas = pedir("GET", ruta)[1]["horas"]
    if horas:
        break
comprobar("TC-03 hay horas disponibles", bool(horas))
if not horas:
    sys.exit("No hay horas libres en los próximos 40 días: revisa los horarios en el panel.")

reserva = {"id_servicio": servicio["id_servicio"], "fecha": fecha, "hora_inicio": horas[0], "nombre": "Camila",
           "apellido": "Vega", "telefono": "+56987654321", "correo": "cvega@mail.cl", "consentimiento": True}
with ThreadPoolExecutor(2) as hilos:
    respuestas = list(hilos.map(lambda _: pedir("POST", "/api/v1/reservas", reserva), range(2)))
comprobar("TC-05/06 dos reservas simultáneas: una 201 y la otra 409",
          sorted(c for c, _ in respuestas) == [201, 409])
id_cita = next((c["id_cita"] for s, c in respuestas if s == 201), None)
comprobar("TC-05 la hora reservada deja de ofrecerse", horas[0] not in pedir("GET", ruta)[1]["horas"])

_, sesion_a = pedir("POST", "/api/v1/auth/login", {"correo": "asistente@rgbeauty.cl", "password": clave_a})
asistente = sesion_a.get("access_token")
comprobar("TC-07 la asistente cancela la cita",
          pedir("PATCH", f"/api/v1/admin/citas/{id_cita}/estado", {"estado": "Cancelada"}, asistente)[0] == 200)
comprobar("TC-07 la hora vuelve a quedar libre", horas[0] in pedir("GET", ruta)[1]["horas"])
comprobar("TC-09 sin sesión da 401", pedir("GET", f"/api/v1/admin/citas?desde={fecha}&hasta={fecha}")[0] == 401)
comprobar("TC-10 la asistente no puede crear servicios (403)",
          pedir("POST", "/api/v1/admin/servicios",
                {"nombre": "Prueba", "precio": 1, "duracion_min": 30}, asistente)[0] == 403)
comprobar("TC-11 datos maliciosos dan 422", pedir("POST", "/api/v1/reservas", {
    **reserva, "nombre": "<script>alert(1)</script>", "correo": "' OR '1'='1' --"})[0] == 422)
_, publico = pedir("GET", ruta)
comprobar("TC-12 la consulta pública no expone datos personales", set(publico) == {"fecha", "horas", "mensaje"})
_, detalle = pedir("GET", f"/api/v1/admin/citas/{id_cita}", token=admin)
comprobar("MongoDB guardó el historial de la cita", len(detalle.get("historial", [])) >= 2)

print(f"\n{'Todo correcto' if not fallos else str(fallos) + ' comprobaciones fallaron'}")
sys.exit(1 if fallos else 0)
