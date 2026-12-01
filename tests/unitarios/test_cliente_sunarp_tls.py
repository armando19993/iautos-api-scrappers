"""RF-5: el cliente de Sunarp verifica TLS (sin red). Uso: python -m tests.unitarios.test_cliente_sunarp_tls"""
import os
import shutil
import ssl
import sys
import tempfile
from unittest import mock

import certifi
import httpx

import tests.entorno  # noqa: F401
import app.procesos.sunarp.cliente_http as cliente_http


def _capturar_cliente():
    capturado = {}
    real = httpx.Client

    def falso(*a, **k):
        capturado.update(k)
        return real(*a, **k)

    return capturado, falso


def _crear(directorio):
    capturado, falso = _capturar_cliente()
    with mock.patch.object(cliente_http.httpx, "Client", falso), \
            mock.patch.object(cliente_http, "DIRECTORIO_CERTS", directorio):
        c = cliente_http.SunarpHTTP()
    c.close()
    return capturado


def test_no_desactiva_la_verificacion():
    with tempfile.TemporaryDirectory() as vacio:
        verify = _crear(vacio)["verify"]
    assert verify is not False and verify is not None


def test_sin_certificados_extra_usa_el_almacen_por_defecto():
    with tempfile.TemporaryDirectory() as vacio:
        assert _crear(vacio)["verify"] is True


def test_con_intermedio_usa_contexto_ssl_que_verifica():
    with tempfile.TemporaryDirectory() as d:
        shutil.copy(certifi.where(), os.path.join(d, "sunarp-intermedio.pem"))
        verify = _crear(d)["verify"]
    assert isinstance(verify, ssl.SSLContext)
    assert verify.verify_mode == ssl.CERT_REQUIRED and verify.check_hostname is True


def test_directorio_inexistente_no_rompe():
    assert _crear(os.path.join(tempfile.gettempdir(), "no-existe-certs-xyz"))["verify"] is True


def test_el_codigo_no_contiene_verify_false():
    with open(cliente_http.__file__, encoding="utf-8") as fh:
        assert "verify=False" not in fh.read()


if __name__ == "__main__":
    from tests.unitarios._ejecutor import ejecutar

    sys.exit(ejecutar(globals()))
