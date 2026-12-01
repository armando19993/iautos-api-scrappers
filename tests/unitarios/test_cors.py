"""RF-4: CORS solo para CORS_ORIGINS (por defecto ninguno). Uso: python -m tests.unitarios.test_cors"""
import importlib
import os
import sys
from unittest import mock

import tests.entorno as entorno
from fastapi.testclient import TestClient

import app.core.config as config


def _app_con(origenes):
    import app.main as principal

    with mock.patch.object(config, "CORS_ORIGINS", origenes):
        return importlib.reload(principal).app


def test_origen_ajeno_sin_cabecera_cors_por_defecto():
    c = TestClient(_app_con([]))
    r = c.get("/health", headers={"Origin": "https://evil.example"})
    assert r.status_code == 200
    assert "access-control-allow-origin" not in r.headers, dict(r.headers)
    assert "access-control-allow-credentials" not in r.headers


def test_preflight_ajeno_no_se_autoriza():
    c = TestClient(_app_con([]))
    r = c.options("/soat", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in r.headers


def test_origen_configurado_si_se_autoriza():
    c = TestClient(_app_con(["https://panel.iautos.test"]))
    r = c.get("/health", headers={"Origin": "https://panel.iautos.test"})
    assert r.headers.get("access-control-allow-origin") == "https://panel.iautos.test"
    assert "access-control-allow-credentials" not in r.headers
    r2 = c.get("/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in r2.headers


def test_config_lee_cors_origins_del_entorno():
    with mock.patch.dict(os.environ, {"CORS_ORIGINS": " https://a.test , https://b.test "}), \
            mock.patch("dotenv.load_dotenv", lambda *a, **k: False):
        cfg = importlib.reload(config)
        assert cfg.CORS_ORIGINS == ["https://a.test", "https://b.test"]
    with mock.patch.dict(os.environ, {"CORS_ORIGINS": ""}), mock.patch("dotenv.load_dotenv", lambda *a, **k: False):
        assert importlib.reload(config).CORS_ORIGINS == []
    importlib.reload(config)


if __name__ == "__main__":
    from tests.unitarios._ejecutor import ejecutar

    sys.exit(ejecutar(globals()))
