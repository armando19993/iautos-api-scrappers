# PRD · Seguridad y contenedor para producción

| Campo | Valor |
|---|---|
| Estado | **Aprobado (01/12/2026) — H1 implementado (pendiente: intermedio TLS de Sunarp y rotación de credenciales)** |
| Nivel | 3 · Mayor (secretos, autenticación, despliegue) |
| Rama | `fix/seguridad-produccion` (desde `main` 907498f) |
| Aprobado por / fecha | Armando Campos · 01/12/2026 |

## 1. Problema

- Credenciales del proxy residencial (9 sesiones) escritas en `app/core/config.py:11-21` y otra en `scripts/probar_proxy.py`; API key de CapSolver en `docker-compose.yml:7` y en la guía de despliegue; usuario y clave de `/docs` en `app/core/seguridad.py:7-8`. Todo está en git.
- Los 14 endpoints de negocio no tienen autenticación (`app/main.py:40`) y el puerto 8000 se publicaba en una IP pública: cualquiera puede gastar el saldo de CapSolver y del proxy.
- Los webhooks de SOAT y MTC van a una URL fija (`app/compartido/webhook.py:7-8`) sin firma; la API NestJS no puede saber si vienen del scraper.
- CORS `*` con credenciales (`app/main.py:32-38`) y `verify=False` en el cliente de Sunarp (`cliente_http.py:29`).
- Cada consulta SOAT/MTC abre su propio Chrome sin tope: con varias consultas a la vez, el servidor se queda sin memoria.
- El contenedor corre como root.

## 2. Objetivo

El scraper corre en producción solo en la red interna, sin secretos en el código, aceptando solo pedidos autenticados de la API NestJS, firmando los webhooks que envía y sin agotar la memoria del servidor.

## 3. Alcance

Dentro: secretos a variables de entorno, autenticación por API key, firma HMAC de webhooks, CORS, verificación TLS, tope de navegadores, contenedor no root y compose de producción. Fuera: cambiar la lógica de scraping, la evasión de captchas o las fuentes; rotar las credenciales (lo hace el responsable de cada cuenta); purgar el historial de git.

## 4. Requisitos

- **RF-1:** `CAPSOLVER_API_KEY`, las sesiones del proxy (`CAPSOLVER_PROXIES`, separadas por coma), `DOCS_USER` y `DOCS_PASSWORD` llegan solo por variables de entorno; `probar_proxy.py` también. Sin valores en código, compose ni documentación.
- **RF-2:** Todos los endpoints de negocio exigen la cabecera `X-API-Key` igual a `SCRAPER_API_KEY` (comparación de tiempo constante); `/` y `/health` siguen públicos. Sin `SCRAPER_API_KEY`, la aplicación no arranca.
- **RF-3:** Los webhooks de SOAT y MTC usan `WEBHOOK_SOAT_URL` y `WEBHOOK_MTC_URL` y se firman con HMAC-SHA256 en el formato de la API NestJS: cabeceras `x-hmac-signature` y `x-hmac-timestamp` (milisegundos), firma sobre `{timestamp}.POST.{ruta}.{cuerpo}`, clave `WEBHOOK_HMAC_SECRET`.
- **RF-4:** CORS solo para los orígenes de `CORS_ORIGINS` (por defecto ninguno, porque lo llama un servidor, no un navegador).
- **RF-5:** El cliente de Sunarp verifica TLS. Si la cadena de Sunarp está incompleta, se agrega el certificado intermedio al almacén del contenedor en lugar de desactivar la verificación.
- **RF-6:** Como máximo `MAX_NAVEGADORES` Chrome a la vez (por defecto 2); los pedidos que excedan esperan su turno o reciben 503 tras `ESPERA_NAVEGADOR_SEG`.
- **RF-7:** El `Dockerfile` corre como usuario no root; el compose de producción no publica puertos al exterior.
- **RNF-1:** Las pruebas sin red (`python -m tests...`) siguen en verde y se agregan pruebas para RF-2, RF-3 y RF-6, sin llamar a sitios reales.
- **RNF-2:** `.env.example` lista todas las variables sin valores.

## 5. Criterios de aceptación

- **CA-1 (RF-1):** gitleaks y una búsqueda en la rama no encuentran credenciales del proxy ni de CapSolver.
- **CA-2 (RF-2):** Sin `X-API-Key` o con una errónea, un endpoint de negocio responde 401 sin abrir Chrome; `/health` responde 200.
- **CA-3 (RF-3):** Un webhook enviado por el scraper es aceptado por el guard HMAC de la API NestJS (prueba con la misma clave y el mismo cuerpo).
- **CA-4 (RF-4):** `Origin: https://evil.example` no recibe `Access-Control-Allow-Origin`.
- **CA-5 (RF-6):** Con `MAX_NAVEGADORES=2`, tres pedidos simultáneos abren como máximo dos navegadores (prueba con un navegador simulado).
- **CA-6 (RF-7):** `docker build` termina y `docker run ... id -u` no es 0.

## 6. Hitos

| Hito | Descripción | Plan | Estado |
|---|---|---|---|
| H1 | Secretos, API key, webhooks firmados, CORS, TLS, tope de navegadores, contenedor | `.claude/plans/h4-seguridad-produccion.plan.md` | Implementado (T5 parcial), pendiente de revisión y PR |

## 7. Riesgos

- Las credenciales siguen en el historial de git hasta que se roten; rotarlas es obligatorio antes de producción.
- El tope de navegadores puede alargar la espera en horas pico; se mide en la prueba de estrés local.
