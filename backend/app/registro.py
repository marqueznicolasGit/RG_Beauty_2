"""MongoDB: logs_auditoria y notificaciones_whatsapp (Actividad 4.3).

Se ejecuta en segundo plano, después del COMMIT en PostgreSQL. Si MongoDB o WhatsApp fallan,
el error queda en logs/errores.log y la reserva NO se deshace.
"""
import json
import logging
import urllib.error
import urllib.request
from datetime import datetime, timezone

from . import config
from .database import mongo

CARPETA = config.BACKEND / "logs"
CARPETA.mkdir(exist_ok=True)


def _logger(nombre: str) -> logging.Logger:
    logger = logging.getLogger(nombre)
    if not logger.handlers:
        archivo = logging.FileHandler(CARPETA / f"{nombre}.log", encoding="utf-8")
        archivo.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(archivo)
        logger.setLevel(logging.INFO)
    return logger


auditoria_log = _logger("auditoria")
errores_log = _logger("errores")


def auditar(id_cita: int, accion: str, quien: dict, detalle: dict, ip: str) -> None:
    documento = {"id_cita": id_cita, "accion": accion, "realizado_por": quien,
                 "detalle_cambio": detalle, "ip_origen": ip, "timestamp": datetime.now(timezone.utc)}
    auditoria_log.info("cita=%s accion=%s usuario=%s cambio=%s", id_cita, accion,
                       quien.get("id_usuario", "cliente"), json.dumps(detalle, ensure_ascii=False))
    try:
        mongo.logs_auditoria.insert_one(documento)
    except Exception:
        errores_log.exception("No se pudo guardar la auditoría en MongoDB (cita %s)", id_cita)


def _enviar_whatsapp(telefono: str, parametros: list[str]) -> tuple[str, int, dict]:
    if not (config.WHATSAPP_TOKEN and config.WHATSAPP_PHONE_ID and config.WHATSAPP_PLANTILLA):
        return "NO_CONFIGURADO", 0, {}
    cuerpo = {
        "messaging_product": "whatsapp",
        "to": telefono.lstrip("+"),
        "type": "template",
        "template": {
            "name": config.WHATSAPP_PLANTILLA,
            "language": {"code": "es"},
            "components": [{"type": "body",
                            "parameters": [{"type": "text", "text": p} for p in parametros]}],
        },
    }
    peticion = urllib.request.Request(
        f"https://graph.facebook.com/v23.0/{config.WHATSAPP_PHONE_ID}/messages",
        data=json.dumps(cuerpo).encode(),
        headers={"Authorization": f"Bearer {config.WHATSAPP_TOKEN}", "Content-Type": "application/json"},
    )
    respuesta = {}
    for intento in (1, 2, 3):
        try:
            with urllib.request.urlopen(peticion, timeout=10) as r:
                return "ENVIADO", intento, {"status_code": r.status, **json.load(r)}
        except urllib.error.HTTPError as e:
            respuesta = {"status_code": e.code}
        except OSError as e:
            respuesta = {"error": type(e).__name__}
    return "ERROR", 3, respuesta


def notificar(evento: str, cita: dict) -> None:
    """La plantilla de Meta debe tener 4 variables: nombre, servicio, fecha y hora."""
    try:
        estado, intentos, respuesta = _enviar_whatsapp(
            cita["telefono"], [cita["nombre"], cita["servicio"], cita["fecha"], cita["hora"]])
        mongo.notificaciones_whatsapp.insert_one({
            "id_cita": cita["id_cita"], "id_cliente": cita["id_cliente"],
            "telefono_destino": cita["telefono"], "tipo_evento": evento, "estado_envio": estado,
            "intentos": intentos, "payload_respuesta_api": respuesta,
            "fecha_envio": datetime.now(timezone.utc),
        })
    except Exception:
        errores_log.exception("Falló la notificación de la cita %s", cita.get("id_cita"))


def historial(id_cita: int) -> list[dict]:
    try:
        documentos = mongo.logs_auditoria.find({"id_cita": id_cita}, {"_id": 0}).sort("timestamp", 1)
        return [{**d, "timestamp": d["timestamp"].replace(tzinfo=timezone.utc).isoformat()} for d in documentos]
    except Exception:
        errores_log.exception("No se pudo leer el historial (cita %s)", id_cita)
        return []
