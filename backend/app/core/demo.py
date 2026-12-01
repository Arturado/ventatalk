"""
Modo demo de solo lectura.

Con DEMO_MODE=true y DEMO_BUSINESS_ID configurado, cualquier request de
escritura (POST/PUT/PATCH/DELETE) autenticada como la cuenta demo recibe 403.
Así el dashboard público se puede recorrer completo sin que nadie altere
los datos de demostración.
"""
from fastapi import Request, Response
from jose import JWTError, jwt
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings

settings = get_settings()

_WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
# Endpoints que deben seguir funcionando aunque escriban (login, refresh de token)
_ALLOWED_PREFIXES = ("/api/v1/auth/login", "/api/v1/auth/refresh")


class DemoReadOnlyMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        if (
            settings.DEMO_MODE
            and settings.DEMO_BUSINESS_ID
            and request.method in _WRITE_METHODS
            and not request.url.path.startswith(_ALLOWED_PREFIXES)
        ):
            auth = request.headers.get("authorization", "")
            if auth.lower().startswith("bearer "):
                try:
                    payload = jwt.decode(auth[7:], settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
                    if payload.get("sub") == settings.DEMO_BUSINESS_ID:
                        return Response(
                            content='{"detail":"Cuenta demo de solo lectura: los cambios están deshabilitados."}',
                            status_code=403,
                            media_type="application/json",
                        )
                except JWTError:
                    pass  # token inválido: que lo rechace la autenticación normal
        return await call_next(request)
