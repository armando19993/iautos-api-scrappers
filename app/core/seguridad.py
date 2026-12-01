import base64
import hmac
import os

import app.core.config as config
from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

DOCS_USER = os.getenv("DOCS_USER", "")
DOCS_PASSWORD = os.getenv("DOCS_PASSWORD", "")
PROTECTED_PATHS = ("/docs", "/redoc", "/openapi.json")


def _iguales(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


_esquema_api_key = APIKeyHeader(name="X-API-Key", auto_error=False)


def requiere_api_key(clave: str | None = Security(_esquema_api_key)):
    esperada = config.SCRAPER_API_KEY
    if not esperada or not clave or not _iguales(clave, esperada):
        raise HTTPException(status_code=401, detail="API key inválida o ausente", headers={"WWW-Authenticate": "ApiKey"})


def exigir_configuracion():
    if not config.SCRAPER_API_KEY:
        raise RuntimeError("SCRAPER_API_KEY no está configurada: la aplicación no arranca sin ella")


class BasicAuthMiddleware(BaseHTTPMiddleware):
    """Middleware que protege las rutas de documentación con HTTP Basic Auth."""

    async def dispatch(self, request: Request, call_next):
        if request.url.path not in PROTECTED_PATHS:
            return await call_next(request)

        if not DOCS_USER or not DOCS_PASSWORD:
            return Response(content="Documentación deshabilitada", status_code=404)

        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Basic "):
            try:
                decoded = base64.b64decode(auth_header[6:]).decode("utf-8")
                user, password = decoded.split(":", 1)
                if _iguales(user, DOCS_USER) & _iguales(password, DOCS_PASSWORD):
                    return await call_next(request)
            except Exception:
                pass

        return Response(
            content="Credenciales inválidas",
            status_code=401,
            headers={"WWW-Authenticate": 'Basic realm="Documentación"'},
        )
