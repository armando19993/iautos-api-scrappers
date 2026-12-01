import base64
import hmac
import os

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

DOCS_USER = os.getenv("DOCS_USER", "")
DOCS_PASSWORD = os.getenv("DOCS_PASSWORD", "")
PROTECTED_PATHS = ("/docs", "/redoc", "/openapi.json")


def _iguales(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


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
