# Plan · H4 · Seguridad y contenedor para producción

| Campo | Valor |
|---|---|
| PRD | `.claude/prds/seguridad-produccion.prd.md` (aprobado 01/12/2026) |
| Rama | `fix/seguridad-produccion` desde `main` 907498f |
| Estado | Aprobado 01/12/2026 (Armando Campos) · Implementado (T5 parcial) |

## Enfoque

1. **Secretos (RF-1):** `app/core/config.py` lee `CAPSOLVER_PROXIES` de entorno (lista separada por comas) y deriva `CAPSOLVER_PROXIES_MTC` como hoy; `app/core/seguridad.py` lee `DOCS_USER`/`DOCS_PASSWORD` (sin ellos, `/docs` queda deshabilitado); `scripts/probar_proxy.py` toma el proxy de `PROXY_PRUEBA`. Se limpian `docker-compose.yml`, `docs/despliegue-vps.md` y `VPS_SETUP.md` (quedan los nombres de variables).
2. **API key (RF-2):** dependencia `requiere_api_key` en `app/core/seguridad.py` con `hmac.compare_digest`, aplicada a los routers de `soat`, `mtc` y `sunarp` en `app/main.py`; `/` y `/health` sin ella. Validación al arrancar: sin `SCRAPER_API_KEY` la app no inicia.
3. **Webhooks firmados (RF-3):** `app/compartido/webhook.py` serializa el cuerpo una vez (`json.dumps(..., separators=(",", ":"), ensure_ascii=False).encode()`), firma `f"{ts}.POST.{ruta}.".encode() + cuerpo` con `WEBHOOK_HMAC_SECRET` y envía esos mismos bytes con `content=`. Las URL salen de `WEBHOOK_SOAT_URL` y `WEBHOOK_MTC_URL`.
4. **CORS y TLS (RF-4, RF-5):** `allow_origins` desde `CORS_ORIGINS`, `allow_credentials=False`; en `cliente_http.py`, `verify=True`; si la cadena de Sunarp falla, se agrega su intermedio en `certs/` y se usa `verify=ssl_context` con ese archivo.
5. **Tope de navegadores (RF-6):** `threading.BoundedSemaphore(MAX_NAVEGADORES)` en `app/compartido/chrome.py`, tomado dentro de `create_driver` y liberado al cerrar el driver (envoltorio con `quit()`); si no se obtiene en `ESPERA_NAVEGADOR_SEG`, excepción que las rutas traducen a 503.
6. **Contenedor (RF-7):** `Dockerfile` con usuario `scraper` (UID 10001), `HEALTHCHECK` a `/health`; `docker-compose.yml` sin `ports:` publicados ni red externa `proxy-net` (la red la define el compose de `iautos-infra`).

### Alternativas descartadas

- Autenticación por JWT de la API NestJS: el scraper es interno y la llama solo un servicio; una API key de servicio es suficiente y más simple.
- Firmar el JSON re-serializado: la API NestJS firmará el cuerpo crudo; se envían exactamente los bytes firmados.

## Archivos afectados

`app/core/config.py`, `app/core/seguridad.py`, `app/main.py`, `app/compartido/webhook.py`, `app/compartido/chrome.py`, `app/procesos/*/rutas.py` (503 por tope), `app/procesos/sunarp/cliente_http.py`, `scripts/probar_proxy.py`, `Dockerfile`, `docker-compose.yml`, `.env.example`, `docs/despliegue-vps.md`, `VPS_SETUP.md`, `tests/unitarios/*` (nuevas).

## Tareas y validación

| # | Tarea | Cubre | Prueba primero | Estado |
|---|---|---|---|---|
| T1 | Secretos a variables de entorno y limpieza de documentación | RF-1, CA-1 | `tests/unitarios/test_config_sin_secretos.py` + gitleaks | [x] |
| T2 | API key en rutas de negocio | RF-2, CA-2 | `tests/unitarios/test_api_key.py` (TestClient, sin abrir Chrome) | [x] |
| T3 | Webhooks firmados | RF-3, CA-3 | `tests/unitarios/test_webhook_firma.py` con vector compartido con la API NestJS | [x] |
| T4 | CORS restringido | RF-4, CA-4 | `tests/unitarios/test_cors.py` | [x] |
| T5 | TLS verificado en Sunarp | RF-5 | `tests/unitarios/test_cliente_sunarp_tls.py` (configuración, sin red) | [~] Verificación y mecanismo `certs/` listos; falta agregar el intermedio de Sunarp (requiere consultar el sitio real) |
| T6 | Tope de navegadores | RF-6, CA-5 | `tests/unitarios/test_tope_navegadores.py` con driver simulado | [x] |
| T7 | Contenedor no root y compose sin puertos | RF-7, CA-6 | `docker build` y `docker run ... id -u` | [x] |
| T8 | Pruebas sin red existentes + nuevas, security-gate | RNF-1, RNF-2 | `python -m tests...` | [x] |

## Despliegue

- Variables nuevas: `SCRAPER_API_KEY`, `WEBHOOK_HMAC_SECRET`, `WEBHOOK_SOAT_URL`, `WEBHOOK_MTC_URL`, `CORS_ORIGINS`, `MAX_NAVEGADORES`, `ESPERA_NAVEGADOR_SEG`, `CAPSOLVER_PROXIES`, `DOCS_USER`, `DOCS_PASSWORD`.
- Revertir: imagen anterior en ECR.

## Riesgos

- Sin las credenciales rotadas cargadas en SSM, SOAT y MTC no funcionan (CapSolver y proxy); Sunarp sí.

## Resultado de la implementación

- T1 a T8 hechas en la rama; las pruebas sin red (`python -m tests...`) salen con código 0.
- T5 parcial: `verify=False` eliminado y `certs/` aceptado como almacén de intermedios; el certificado intermedio de Sunarp no se agregó porque obtenerlo exige conectarse al sitio real. Pendiente de verificación en un entorno con salida a Sunarp.
- `VPS_SETUP.md` no existe en el repo: no hubo nada que limpiar.
- El PRD habla de 14 endpoints; la API tiene 12 de negocio (el snapshot lo confirma).
- Las credenciales siguen en el historial de git hasta rotarlas.
