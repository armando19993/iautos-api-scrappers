"""RF-2: los endpoints de negocio exigen X-API-Key; / y /health siguen publicos.
Nunca se abre Chrome: los servicios se reemplazan por simulaciones que fallan si se llaman.
Uso: python -m tests.unitarios.test_api_key"""
import importlib
import os
import sys
from unittest import mock

import tests.entorno as entorno
from fastapi.testclient import TestClient

import app.main as principal
from app.main import app

PUBLICAS = {"/", "/health", "/docs", "/docs/oauth2-redirect", "/redoc", "/openapi.json"}
LLAMADAS = []


def _rutas(routes, prefijo=""):
    for r in routes:
        router = getattr(r, "original_router", None)
        if router is not None:
            contexto = getattr(r, "include_context", None)
            yield from _rutas(router.routes, prefijo + (getattr(contexto, "prefix", "") or ""))
        else:
            yield prefijo + r.path, sorted(m for m in (getattr(r, "methods", None) or []) if m not in ("HEAD", "OPTIONS"))


def _negocio():
    return [(p, m) for p, ms in _rutas(app.routes) for m in ms if p not in PUBLICAS]


def _prohibido(*a, **k):
    LLAMADAS.append(a)
    raise AssertionError("no debe abrirse Chrome ni llamarse al servicio sin autenticar")


def _parchear_servicios():
    import app.procesos.mtc.servicio as mtc
    import app.procesos.soat.servicio as soat
    import app.procesos.sunarp.servicio as sunarp

    parches = []
    for modulo in (soat, mtc, sunarp):
        for nombre in dir(modulo):
            if nombre.startswith("_run") or nombre.startswith("consultar"):
                parches.append(mock.patch.object(modulo, nombre, _prohibido))
    return parches


def _llamar(c, metodo, ruta, **kw):
    return c.request(metodo, ruta, **kw)


def test_hay_doce_endpoints_de_negocio():
    assert len(_negocio()) == 12, _negocio()


def test_sin_cabecera_responde_401():
    parches = _parchear_servicios()
    for p in parches:
        p.start()
    try:
        c = TestClient(app)
        for ruta, metodo in _negocio():
            r = _llamar(c, metodo, ruta, json={"placa": "ABC123", "vehiculoId": 1, "empresaId": 1})
            assert r.status_code == 401, (metodo, ruta, r.status_code)
        assert not LLAMADAS
    finally:
        for p in parches:
            p.stop()


def test_clave_erronea_responde_401():
    parches = _parchear_servicios()
    for p in parches:
        p.start()
    try:
        c = TestClient(app)
        for ruta, metodo in _negocio():
            r = _llamar(c, metodo, ruta, headers={"X-API-Key": "otra-clave"},
                        json={"placa": "ABC123", "vehiculoId": 1, "empresaId": 1})
            assert r.status_code == 401, (metodo, ruta, r.status_code)
        assert not LLAMADAS
    finally:
        for p in parches:
            p.stop()


def test_clave_correcta_pasa_la_autenticacion():
    import app.procesos.soat.servicio as soat

    with mock.patch.object(soat, "consultar", lambda *a, **k: {"success": True, "placa": "ABC123"}):
        r = TestClient(app).post("/soat", headers={"X-API-Key": entorno.SCRAPER_API_KEY},
                                 json={"placa": "ABC123", "vehiculoId": 1})
    assert r.status_code == 200, r.status_code


def test_publicas_siguen_abiertas():
    c = TestClient(app)
    assert c.get("/health").status_code == 200
    assert c.get("/").status_code == 200


def test_compara_en_tiempo_constante():
    import inspect

    import app.core.seguridad as seguridad

    assert "compare_digest" in inspect.getsource(seguridad.requiere_api_key) + inspect.getsource(seguridad._iguales)


def test_sin_clave_configurada_no_arranca():
    import app.core.config as config

    with mock.patch.object(config, "SCRAPER_API_KEY", ""):
        try:
            importlib.reload(principal)
        except RuntimeError as e:
            assert "SCRAPER_API_KEY" in str(e)
        else:
            raise AssertionError("la aplicacion arranco sin SCRAPER_API_KEY")
    importlib.reload(principal)


if __name__ == "__main__":
    from tests.unitarios._ejecutor import ejecutar

    sys.exit(ejecutar(globals()))
