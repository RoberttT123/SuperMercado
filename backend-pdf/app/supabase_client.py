"""
Conexión a Supabase: una por negocio.

`supabase` se sigue usando igual que siempre (supabase.table("x")...), pero ya no
es un cliente suelto: en cada petición apunta a la base de datos del negocio
activo (ver app/negocios.py). Así los más de 100 usos que hay en los routers no
cambian, y un negocio nunca puede leer ni escribir en la base del otro.

Para casos donde no hay una petición (el login, scripts) se usa db_de("<negocio>").
"""
import threading

import httpx
from dotenv import load_dotenv
from supabase import create_client
from supabase.lib.client_options import SyncClientOptions

from app.negocios import (
    NEGOCIOS,
    NegocioNoConfigurado,
    credenciales,
    motivo_no_disponible,
    negocio_activo,
)

load_dotenv()

_clientes = {}
_candado = threading.Lock()


def _nuevo_cliente(negocio_id: str):
    cred = credenciales(negocio_id)
    if cred is None:
        raise NegocioNoConfigurado(
            f"{NEGOCIOS[negocio_id]['nombre']} todavía no está configurado en el servidor "
            f"({motivo_no_disponible(negocio_id)})."
        )
    url, llave = cred

    # Por defecto, el cliente de Supabase usa UNA sola conexión HTTP/2 compartida.
    # FastAPI atiende varias peticiones a la vez en hilos distintos (el Dashboard
    # pide 5 cosas en paralelo), y cuando varios hilos usan esa misma conexión se
    # pisan: falla una lectura ("[Errno 11] Resource temporarily unavailable") y
    # arrastra a todas las consultas en curso, que terminan en error 500.
    # Con HTTP/1.1, httpx usa un pool: cada consulta simultánea va por su propia
    # conexión y no se pisan.  (Cada negocio tiene su propio pool.)
    http = httpx.Client(
        http2=False,
        timeout=httpx.Timeout(120.0, connect=15.0),  # 120 s, igual que el valor por defecto de Supabase
        limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
        follow_redirects=True,
    )
    return create_client(url, llave, options=SyncClientOptions(httpx_client=http))


def db_de(negocio_id: str):
    """Cliente de Supabase de un negocio concreto (se crea la primera vez que se pide)."""
    if negocio_id not in NEGOCIOS:
        raise KeyError(f"Negocio desconocido: {negocio_id!r}")
    cliente = _clientes.get(negocio_id)
    if cliente is None:
        with _candado:
            cliente = _clientes.get(negocio_id)
            if cliente is None:
                cliente = _clientes[negocio_id] = _nuevo_cliente(negocio_id)
    return cliente


class _SupabaseDelNegocioActivo:
    """Se comporta como un cliente de Supabase, pero elige la base de datos en cada uso."""

    def __getattr__(self, nombre):
        return getattr(db_de(negocio_activo()), nombre)

    def __repr__(self):
        return "<supabase del negocio activo>"


supabase = _SupabaseDelNegocioActivo()
