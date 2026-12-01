"""RF-6: como maximo MAX_NAVEGADORES Chrome a la vez; el resto espera o recibe 503.
Navegador simulado: no se abre Chrome. Uso: python -m tests.unitarios.test_tope_navegadores"""
import sys
import threading
import time
from unittest import mock

import tests.entorno as entorno
from fastapi.testclient import TestClient

import app.compartido.chrome as chrome


class FalsoChrome:
    abiertos = 0
    maximo = 0
    cierres = 0
    lock = threading.Lock()
    fallar = False

    def __init__(self, options=None, version_main=None, **kw):
        if FalsoChrome.fallar:
            raise RuntimeError("no arranca")
        with FalsoChrome.lock:
            FalsoChrome.abiertos += 1
            FalsoChrome.maximo = max(FalsoChrome.maximo, FalsoChrome.abiertos)
        self.title = "falso"

    def get(self, url):
        return None

    def quit(self):
        with FalsoChrome.lock:
            FalsoChrome.abiertos -= 1
            FalsoChrome.cierres += 1


def _preparar(maximo, espera):
    FalsoChrome.abiertos = FalsoChrome.maximo = FalsoChrome.cierres = 0
    FalsoChrome.fallar = False
    chrome.configurar_tope(maximo, espera)


def _parches():
    return (mock.patch.object(chrome.uc, "Chrome", FalsoChrome),
            mock.patch.object(chrome, "detect_chrome_version", lambda: 150))


def test_tres_pedidos_abren_como_maximo_dos():
    p1, p2 = _parches()
    with p1, p2:
        _preparar(2, 5)
        errores = []

        def trabajo():
            try:
                d = chrome.create_driver(object())
                time.sleep(0.3)
                d.quit()
            except Exception as e:
                errores.append(e)

        hilos = [threading.Thread(target=trabajo) for _ in range(3)]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join()
        assert not errores, errores
        assert FalsoChrome.maximo == 2, FalsoChrome.maximo
        assert FalsoChrome.cierres == 3 and FalsoChrome.abiertos == 0


def test_excedente_recibe_error_tras_la_espera():
    p1, p2 = _parches()
    with p1, p2:
        _preparar(2, 0.2)
        a = chrome.create_driver(object())
        b = chrome.create_driver(object())
        inicio = time.monotonic()
        try:
            chrome.create_driver(object())
        except chrome.NavegadoresOcupados:
            pass
        else:
            raise AssertionError("el tercer navegador debio esperar y fallar")
        assert 0.15 <= time.monotonic() - inicio < 2
        assert FalsoChrome.abiertos == 2
        a.quit()
        c = chrome.create_driver(object())
        b.quit()
        c.quit()
        assert FalsoChrome.abiertos == 0


def test_quit_repetido_libera_un_solo_cupo():
    p1, p2 = _parches()
    with p1, p2:
        _preparar(1, 0.1)
        d = chrome.create_driver(object())
        d.quit()
        d.quit()
        e = chrome.create_driver(object())
        try:
            chrome.create_driver(object())
        except chrome.NavegadoresOcupados:
            pass
        else:
            raise AssertionError("un quit repetido no debe crear cupos extra")
        e.quit()


def test_fallo_al_abrir_libera_el_cupo():
    p1, p2 = _parches()
    with p1, p2:
        _preparar(1, 0.1)
        FalsoChrome.fallar = True
        try:
            chrome.create_driver(object())
        except RuntimeError:
            pass
        FalsoChrome.fallar = False
        d = chrome.create_driver(object())
        d.quit()


def test_el_envoltorio_delega_en_el_navegador():
    p1, p2 = _parches()
    with p1, p2:
        _preparar(1, 0.1)
        d = chrome.create_driver(object())
        assert d.title == "falso" and d.get("x") is None
        d.quit()


def test_la_api_responde_503_si_no_hay_cupo():
    from app.main import app
    import app.procesos.soat.servicio as soat

    def sin_cupo(*a, **k):
        raise chrome.NavegadoresOcupados("sin cupo")

    with mock.patch.object(soat, "consultar", sin_cupo):
        r = TestClient(app).post("/soat", headers={"X-API-Key": entorno.SCRAPER_API_KEY},
                                 json={"placa": "ABC123", "vehiculoId": 1})
    assert r.status_code == 503, r.status_code
    assert "detail" in r.json()


if __name__ == "__main__":
    from tests.unitarios._ejecutor import ejecutar

    sys.exit(ejecutar(globals()))
