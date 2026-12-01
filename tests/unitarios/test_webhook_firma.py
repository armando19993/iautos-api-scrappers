"""RF-3: webhooks firmados con HMAC-SHA256 sobre los bytes exactos enviados.
Vector compartido con la API NestJS. Sin red: el cliente HTTP se reemplaza por una simulacion.
Uso: python -m tests.unitarios.test_webhook_firma"""
import hashlib
import hmac
import json
import sys
from unittest import mock

import tests.entorno as entorno
import app.compartido.webhook as webhook

SECRETO = "secreto-de-prueba-iautos"
TS = 1700000000000
RUTA = "/api/v1/soat/webhook"
CUERPO = b'{"placa":"ABC123","estado":"VIGENTE"}'
FIRMA = "d50c18bc41261b58a1d5573a9fdc73545bfd8483592e33b13671565edf237a01"


class _Respuesta:
    status_code = 200
    text = "{}"

    def json(self):
        return {"ok": True}


class _Cliente:
    envios = []

    def __init__(self, *a, **k):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def post(self, url, **kw):
        _Cliente.envios.append((url, kw))
        return _Respuesta()


def test_vector_compartido():
    assert webhook.firmar(SECRETO, TS, RUTA, CUERPO) == FIRMA


def test_vector_con_hmac_directo():
    esperado = hmac.new(SECRETO.encode(), f"{TS}.POST.{RUTA}.".encode() + CUERPO, hashlib.sha256).hexdigest()
    assert esperado == FIRMA


def test_serializacion_compacta_y_utf8():
    cuerpo = webhook.serializar({"placa": "ABC123", "estado": "VIGENTE"})
    assert cuerpo == CUERPO
    assert webhook.serializar({"n": "peruano \u00f1"}) == '{"n":"peruano \u00f1"}'.encode("utf-8")


def _enviar(source, payload):
    _Cliente.envios = []
    with mock.patch.object(webhook.httpx, "Client", _Cliente), \
            mock.patch.object(webhook, "WEBHOOK_HMAC_SECRET", entorno.HMAC_SECRET), \
            mock.patch.object(webhook.time, "time", lambda: 1700000000.0):
        resp = webhook.send_to_webhook(payload, source=source)
    assert resp == {"ok": True}, resp
    assert len(_Cliente.envios) == 1
    return _Cliente.envios[0]


def test_envio_soat_firma_los_bytes_enviados():
    url, kw = _enviar("soat", {"placa": "ABC123", "estado": "VIGENTE"})
    assert url == "https://receptor.test/api/v1/soat/webhook"
    assert "json" not in kw
    assert kw["content"] == CUERPO
    cab = kw["headers"]
    assert cab["Content-Type"] == "application/json"
    assert cab["x-hmac-timestamp"] == str(TS)
    firma = hmac.new(entorno.HMAC_SECRET.encode(), f"{TS}.POST./api/v1/soat/webhook.".encode() + kw["content"],
                     hashlib.sha256).hexdigest()
    assert cab["x-hmac-signature"] == firma


def test_envio_mtc_usa_su_ruta():
    url, kw = _enviar("mtc", {"placa": "ABC123"})
    assert url == "https://receptor.test/api/v1/revision-tecnica/webhook"
    firma = hmac.new(entorno.HMAC_SECRET.encode(),
                     f"{TS}.POST./api/v1/revision-tecnica/webhook.".encode() + kw["content"],
                     hashlib.sha256).hexdigest()
    assert kw["headers"]["x-hmac-signature"] == firma


def test_sin_secreto_no_envia():
    _Cliente.envios = []
    with mock.patch.object(webhook.httpx, "Client", _Cliente), mock.patch.object(webhook, "WEBHOOK_HMAC_SECRET", ""):
        resp = webhook.send_to_webhook({"placa": "ABC123"}, source="soat")
    assert "webhook_error" in resp and not _Cliente.envios


def test_sin_url_no_envia():
    _Cliente.envios = []
    with mock.patch.object(webhook.httpx, "Client", _Cliente), mock.patch.object(webhook, "WEBHOOK_SOAT_URL", ""), \
            mock.patch.object(webhook, "WEBHOOK_HMAC_SECRET", entorno.HMAC_SECRET):
        resp = webhook.send_to_webhook({"placa": "ABC123"}, source="soat")
    assert "webhook_error" in resp and not _Cliente.envios


if __name__ == "__main__":
    from tests.unitarios._ejecutor import ejecutar

    sys.exit(ejecutar(globals()))
