"""
Control de acceso de la API.

- usuario_actual: exige un token válido y vigente (401 si no hay o expiró).
- solo(...roles): además exige uno de esos roles (403 si no).
- modulo(nombre): exige que el rol pueda usar ese módulo EN ESE NEGOCIO
  (los permisos de cada negocio están en app/negocios.py).
- NegocioMiddleware: lee el negocio que viene dentro del token y lo deja activo
  durante la petición, para que `supabase` apunte a la base de datos correcta.
- Renovación: cuando al token le queda menos de lo que dura una sesión menos
  una hora (o sea, se emitió hace más de una hora), se vuelve a leer el usuario
  de la base de datos y se emite un token nuevo, que el middleware de main.py
  devuelve en la cabecera X-Nuevo-Token. Así la sesión no vence mientras se usa,
  y si el admin cambia el rol de alguien, el cambio se aplica en máximo una hora.
"""
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, Request
from jose import jwt, JWTError, ExpiredSignatureError
from starlette.datastructures import Headers

from app.negocios import (  # noqa: F401  (los roles se siguen importando desde aquí)
    ADMIN, CAJERO, VENDEDOR, TODOS, GESTION,
    NEGOCIOS, NEGOCIO_POR_DEFECTO,
    fijar_negocio, soltar_negocio, negocio_activo_o_none, roles_de_modulo,
)
from app.supabase_client import db_de
from app.core.security import SECRET_KEY, ALGORITHM, DURACION_SESION, create_access_token

CABECERA_TOKEN_NUEVO = "X-Nuevo-Token"
RENOVAR_DESPUES_DE = timedelta(hours=1)


def _token_de_cabecera(cabecera):
    cabecera = cabecera or ""
    if cabecera.lower().startswith("bearer "):
        return cabecera.split(" ", 1)[1].strip() or None
    return None


def _token(request: Request):
    return _token_de_cabecera(request.headers.get("authorization"))


def _negocio_del_payload(payload: dict):
    """Las sesiones viejas no traen negocio: eran del supermercado."""
    negocio = payload.get("negocio") or NEGOCIO_POR_DEFECTO
    return negocio if isinstance(negocio, str) and negocio in NEGOCIOS else None


class NegocioMiddleware:
    """Deja anotado el negocio de la sesión mientras dura la petición.

    Es un middleware ASGI "puro" (no BaseHTTPMiddleware) a propósito: la petición
    se ejecuta en esta misma tarea, sin intermediarios, así que el negocio anotado
    aquí lo ven con seguridad los endpoints, las dependencias y los hilos que
    FastAPI usa para las funciones normales. Cada petición tiene su propio valor.

    Solo lee el token si su firma es válida; si no hay token (login, /health) o es
    inválido no anota nada, y los endpoints protegidos responden 401 por su cuenta.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket"):
            return await self.app(scope, receive, send)

        marca = None
        token = _token_de_cabecera(Headers(scope=scope).get("authorization"))
        if token:
            try:
                negocio = _negocio_del_payload(jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM]))
            except JWTError:
                negocio = None
            if negocio:
                marca = fijar_negocio(negocio)
        try:
            await self.app(scope, receive, send)
        finally:
            if marca is not None:
                soltar_negocio(marca)


def usuario_actual(request: Request) -> dict:
    token = _token(request)
    if not token:
        raise HTTPException(status_code=401, detail="Inicia sesión para continuar")
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Tu sesión expiró, vuelve a iniciar sesión")
    except JWTError:
        raise HTTPException(status_code=401, detail="Sesión no válida, vuelve a iniciar sesión")

    username = payload.get("sub")
    negocio = _negocio_del_payload(payload)
    if not username or not negocio:
        raise HTTPException(status_code=401, detail="Sesión no válida, vuelve a iniciar sesión")

    # Seguro contra mezclas: el negocio que NegocioMiddleware dejó activo tiene que
    # ser el del token. Si no coincide (no debería pasar) se corta antes de tocar datos.
    if negocio_activo_o_none() != negocio:
        raise HTTPException(status_code=500, detail="No se pudo determinar el negocio de la sesión")

    usuario = {"username": username, "role": payload.get("role"), "negocio": negocio}

    restante = datetime.fromtimestamp(payload.get("exp", 0), tz=timezone.utc) - datetime.now(timezone.utc)
    if restante < DURACION_SESION - RENOVAR_DESPUES_DE:
        filas = db_de(negocio).table("usuarios").select("username, role").eq("username", username).execute().data
        if not filas:
            raise HTTPException(status_code=401, detail="Tu usuario ya no existe, consulta con el administrador")
        usuario = {"username": filas[0]["username"], "role": filas[0]["role"], "negocio": negocio}
        request.state.token_renovado = create_access_token(
            {"sub": usuario["username"], "role": usuario["role"], "negocio": negocio}
        )

    request.state.usuario = usuario
    return usuario


def solo(*roles: str):
    """Dependencia que deja pasar solo a los roles indicados."""
    def verificar_rol(usuario: dict = Depends(usuario_actual)) -> dict:
        if usuario.get("role") not in roles:
            raise HTTPException(status_code=403, detail="No tienes permiso para esta acción")
        return usuario
    return verificar_rol


def modulo(nombre: str):
    """Dependencia que deja pasar solo a los roles que pueden usar ese módulo en el negocio de la sesión."""
    def verificar_modulo(usuario: dict = Depends(usuario_actual)) -> dict:
        if usuario.get("role") not in roles_de_modulo(usuario["negocio"], nombre):
            raise HTTPException(status_code=403, detail="No tienes permiso para esta acción")
        return usuario
    return verificar_modulo


SOLO_GESTION = [Depends(solo(*GESTION))]
