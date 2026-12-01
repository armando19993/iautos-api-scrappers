"""RF-7 (estatico): el Dockerfile no corre como root y el compose no publica puertos.
La verificacion real es docker build + docker run --rm <imagen> id -u.
Uso: python -m tests.unitarios.test_contenedor"""
import os
import re
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _leer(nombre):
    with open(os.path.join(RAIZ, nombre), encoding="utf-8") as fh:
        return fh.read()


def test_dockerfile_cambia_a_usuario_no_root():
    lineas = [l.strip() for l in _leer("Dockerfile").splitlines()]
    usuarios = [l for l in lineas if l.upper().startswith("USER ")]
    assert usuarios, "falta USER"
    ultimo = usuarios[-1].split(None, 1)[1].strip()
    assert ultimo not in ("root", "0", "0:0"), ultimo
    assert any("10001" in l for l in lineas), "falta el UID 10001"


def test_dockerfile_tiene_healthcheck_a_health():
    texto = _leer("Dockerfile")
    assert re.search(r"^HEALTHCHECK\b", texto, re.M) and "/health" in texto


def test_compose_sin_puertos_publicados_ni_red_externa():
    texto = _leer("docker-compose.yml")
    assert not re.search(r"^\s*ports:", texto, re.M), "el compose publica puertos"
    assert "proxy-net" not in texto and "external:" not in texto


def test_compose_pasa_las_variables_de_seguridad():
    texto = _leer("docker-compose.yml")
    for var in ("SCRAPER_API_KEY", "WEBHOOK_HMAC_SECRET", "WEBHOOK_SOAT_URL", "WEBHOOK_MTC_URL",
                "CAPSOLVER_PROXIES", "CAPSOLVER_API_KEY", "DOCS_USER", "DOCS_PASSWORD",
                "MAX_NAVEGADORES", "CORS_ORIGINS"):
        assert f"${{{var}" in texto, f"falta {var} en el compose"


if __name__ == "__main__":
    from tests.unitarios._ejecutor import ejecutar

    sys.exit(ejecutar(globals()))
