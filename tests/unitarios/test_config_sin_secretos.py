"""RF-1: ningun secreto en codigo, compose ni documentacion; todo llega por entorno.
Uso: python -m tests.unitarios.test_config_sin_secretos"""
import importlib
import os
import re
import subprocess
import sys
from unittest import mock

import tests.entorno

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ESTE_ARCHIVO = os.path.abspath(__file__)

PATRON_CAPSOLVER = re.compile(r"CAP-[A-Za-z0-9]{20,}")
PATRON_PROXY = re.compile(r":\d{2,5}:[^:\s'\"]{3,}:[^:\s'\"]{6,}")
PATRON_ASIGNACION_DOCS = re.compile(r"""DOCS_(USER|PASSWORD)\s*=\s*["'][^"']""")
PATRON_COMPOSE_CLAVE = re.compile(r"CAPSOLVER_API_KEY\s*[=:]\s*[^\s$\"'{]")


def _archivos_rastreados():
    salida = subprocess.check_output(["git", "ls-files"], cwd=RAIZ, text=True, encoding="utf-8")
    for rel in salida.splitlines():
        ruta = os.path.join(RAIZ, rel)
        if os.path.abspath(ruta) == ESTE_ARCHIVO or not os.path.isfile(ruta):
            continue
        if rel == "tests/entorno.py" or rel.endswith((".png", ".jpg", ".pyc", ".snapshot.json")):
            continue
        yield rel, ruta


def _recargar_config(entorno):
    import app.core.config as config

    with mock.patch.dict(os.environ, entorno, clear=False), mock.patch("dotenv.load_dotenv", lambda *a, **k: False):
        return importlib.reload(config)


def test_proxies_desde_entorno():
    cfg = _recargar_config({"CAPSOLVER_PROXIES": "h1:1000:u1:p1-country_ANY-s1, h2:2000:u2:p2-country_ANY-s2"})
    assert cfg.CAPSOLVER_PROXIES == ["h1:1000:u1:p1-country_ANY-s1", "h2:2000:u2:p2-country_ANY-s2"]
    assert cfg.CAPSOLVER_PROXIES_MTC == ["h1:1000:u1:p1-country_PE-s1", "h2:2000:u2:p2-country_PE-s2"]


def test_proxies_vacios_sin_variable():
    cfg = _recargar_config({"CAPSOLVER_PROXIES": ""})
    assert cfg.CAPSOLVER_PROXIES == [] and cfg.CAPSOLVER_PROXIES_MTC == []


def test_docs_desde_entorno():
    import app.core.seguridad as seguridad

    with mock.patch.dict(os.environ, {"DOCS_USER": "u-prueba", "DOCS_PASSWORD": "c-prueba"}):
        importlib.reload(seguridad)
        assert seguridad.DOCS_USER == "u-prueba" and seguridad.DOCS_PASSWORD == "c-prueba"
    with mock.patch.dict(os.environ, {"DOCS_USER": "", "DOCS_PASSWORD": ""}):
        importlib.reload(seguridad)
        assert not seguridad.DOCS_USER and not seguridad.DOCS_PASSWORD
    importlib.reload(seguridad)


def test_docs_deshabilitada_sin_credenciales():
    import app.core.seguridad as seguridad
    from starlette.applications import Starlette
    from starlette.testclient import TestClient

    with mock.patch.dict(os.environ, {"DOCS_USER": "", "DOCS_PASSWORD": ""}):
        importlib.reload(seguridad)
        app = Starlette()
        app.add_middleware(seguridad.BasicAuthMiddleware)
        r = TestClient(app).get("/docs", auth=("", ""))
        assert r.status_code == 404
    importlib.reload(seguridad)


def test_sin_secretos_en_archivos_rastreados():
    hallazgos = []
    for rel, ruta in _archivos_rastreados():
        try:
            with open(ruta, encoding="utf-8") as fh:
                texto = fh.read()
        except (UnicodeDecodeError, OSError):
            continue
        for nombre, patron in (("capsolver", PATRON_CAPSOLVER), ("proxy", PATRON_PROXY),
                               ("docs", PATRON_ASIGNACION_DOCS)):
            if patron.search(texto):
                hallazgos.append((rel, nombre))
        if rel == "docker-compose.yml" and PATRON_COMPOSE_CLAVE.search(texto):
            hallazgos.append((rel, "compose"))
    assert not hallazgos, f"posibles secretos (solo ruta y tipo): {hallazgos}"


def test_probar_proxy_usa_entorno():
    with open(os.path.join(RAIZ, "scripts", "probar_proxy.py"), encoding="utf-8") as fh:
        texto = fh.read()
    assert "PROXY_PRUEBA" in texto and "os.environ" in texto


if __name__ == "__main__":
    from tests.unitarios._ejecutor import ejecutar

    sys.exit(ejecutar(globals()))
