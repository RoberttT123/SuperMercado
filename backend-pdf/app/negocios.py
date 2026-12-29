"""
Negocios que atiende la aplicación.

La app y el servidor son UNOS SOLOS, pero cada negocio tiene SU PROPIA base de
datos (un proyecto de Supabase aparte): productos, clientes, caja, ventas y
usuarios de un negocio nunca se mezclan con los del otro.

Cómo se decide a qué base de datos va cada petición:
  1. Al iniciar sesión la persona elige el negocio y el backend valida usuario y
     contraseña SOLO contra la base de ESE negocio (app/routers/auth.py).
  2. El token de sesión lleva el negocio dentro, firmado con SECRET_KEY: no se
     puede cambiar sin esa clave.
  3. En cada petición, NegocioMiddleware (app/core/auth.py) lee el token y deja
     anotado el negocio "activo". Desde ahí `supabase` (app/supabase_client.py)
     apunta únicamente a la base de datos de ese negocio.

Para agregar un negocio nuevo: agrega un bloque en NEGOCIOS, crea su proyecto de
Supabase y define sus dos variables de entorno en el .env y en Render
(SUPABASE_URL_<ID> y SUPABASE_KEY_<ID>, con el id en mayúsculas).
"""
import os
from contextlib import contextmanager
from contextvars import ContextVar

from dotenv import load_dotenv

load_dotenv()

# ── Roles ─────────────────────────────────────────────────────────────
ADMIN = "admin"
CAJERO = "cajero"
VENDEDOR = "vendedor"
TODOS = (ADMIN, CAJERO, VENDEDOR)
GESTION = (ADMIN, CAJERO)
SOLO_ADMIN = (ADMIN,)
NADIE = ()

# Las sesiones y usuarios que ya existían (antes de haber dos negocios) son del
# supermercado, así que nadie tiene que volver a iniciar sesión por este cambio.
NEGOCIO_POR_DEFECTO = "cori"


# ── Los negocios ──────────────────────────────────────────────────────
# "api": qué roles pueden usar cada módulo del backend (lo hace cumplir main.py).
# "pantallas": qué pantallas ve cada rol en el menú de la app (el frontend lo
#              pide a /negocio/config, así que solo se cambia aquí).
# "funciones": características que el negocio tiene prendidas. "promociones" necesita haber
#              ejecutado sql/promociones.sql en SU base de datos; si no, déjala en False.
#              "lotes_compra" (cada compra guarda su fecha y su precio de compra, y el POS deja vender con
#              el precio de la compra elegida) necesita sql/lotes_compra.sql en SU base de datos; si todavía
#              no se ejecutó, la app sigue como siempre y se activa sola al instalarlo.
# "permisos": acciones puntuales de la caja y quién puede hacerlas: cambiar a mano el precio
#              de un producto en la venta y escribir un descuento libre en Bs. (el servidor
#              lo exige y el POS oculta esos campos a quien no puede).
# Para dar o quitar un permiso basta con editar estas listas.
NEGOCIOS = {
    "cori": {
        "nombre": "Almacén Cori",
        "slogan": "Precio, calidad y confianza.",
        "ciudad": "Beni",
        "pdf": {
            "titulo": "ALMACEN CORI", "nombre": "Almacen Cori", "pie": "su tienda de confianza",
            "principal": (255, 107, 43),      # franja del encabezado y líneas
            "acento": (255, 107, 43),         # totales
            "aviso_fondo": (255, 235, 210), "aviso_texto": (150, 60, 0),
            "fila": (252, 248, 244),          # filas alternas de las tablas
            "excel_principal": "FF6B2B", "excel_titulo": "E85510",
        },
        "env_url": "SUPABASE_URL",
        "env_key": "SUPABASE_KEY",
        "api": {
            "dashboard": GESTION,
            "caja": GESTION,
            "ventas": GESTION,
            "reportes": GESTION,
            "proveedores": GESTION,
            "categorias": GESTION,
            "inventario": TODOS,        # escrituras: solo admin/cajero (lo exige el propio router)
            "clientes": TODOS,          # borrar: solo admin/cajero (lo exige el propio router)
            "pedidos": (ADMIN, VENDEDOR),
            "pedidos_vendedores": GESTION,   # solo MIRAR los pedidos que toman los vendedores (la caja no los entrega ni los cambia)
            "historial": SOLO_ADMIN,
            "promociones": NADIE,       # el supermercado no las usa (todavía)
        },
        "pantallas": {
            "dashboard": GESTION,
            "caja": GESTION,
            "pos": GESTION,
            "inventario": GESTION,
            "clientes": TODOS,
            "pedidos_vendedores": GESTION,   # «Pedidos» en el menú del admin y del cajero, debajo de Clientes
            "reportes": GESTION,
            "proveedores": GESTION,
            "historial": SOLO_ADMIN,
            "pedidos": (VENDEDOR,),
        },
        "funciones": {"promociones": False, "lotes_compra": True},
        "permisos": {"precio_manual": TODOS, "descuento_manual": TODOS},
    },
    "bolomarket": {
        "nombre": "BoloMarket Licorería",
        "slogan": "Buenas bebidas, mejores momentos.",
        "ciudad": "Rurrenabaque",
        "pdf": {
            "titulo": "BOLOMARKET LICORERIA", "nombre": "BoloMarket Licoreria", "pie": "su licoreria de confianza",
            "principal": (8, 14, 8),
            "acento": (11, 122, 11),
            "aviso_fondo": (226, 247, 229), "aviso_texto": (10, 90, 20),
            "fila": (246, 250, 246),
            "excel_principal": "0B7A0B", "excel_titulo": "0B7A0B",
        },
        "env_url": "SUPABASE_URL_BOLOMARKET",
        "env_key": "SUPABASE_KEY_BOLOMARKET",
        "api": {
            "dashboard": SOLO_ADMIN,    # aquí el dashboard es solo del admin
            "caja": GESTION,
            "ventas": GESTION,
            "reportes": GESTION,
            "proveedores": GESTION,
            "categorias": GESTION,
            "inventario": TODOS,
            "clientes": TODOS,
            "pedidos": NADIE,           # la licorería no usa preventa con vendedores
            "pedidos_vendedores": NADIE,   # (sin vendedores no hay pedidos que mirar)
            "historial": SOLO_ADMIN,
            "promociones": SOLO_ADMIN,  # crear, editar y pausar promociones y combos
        },
        "pantallas": {
            "dashboard": SOLO_ADMIN,
            "caja": GESTION,
            "pos": GESTION,
            "inventario": GESTION,
            "clientes": TODOS,
            "reportes": GESTION,
            "proveedores": GESTION,
            "historial": SOLO_ADMIN,
            "pedidos": NADIE,
            "pedidos_vendedores": NADIE,
            "promociones": SOLO_ADMIN,
        },
        "funciones": {"promociones": True, "lotes_compra": False},
        # El cajero vende al precio de lista y con las promociones; rebajas a mano, solo el admin
        "permisos": {"precio_manual": SOLO_ADMIN, "descuento_manual": SOLO_ADMIN},
    },
}


class NegocioNoConfigurado(RuntimeError):
    """El negocio existe en NEGOCIOS pero su base de datos no está configurada en este servidor."""


# ── Consultas sobre la configuración ──────────────────────────────────
def _valor_de_entorno(nombre: str) -> str:
    return (os.getenv(nombre) or "").strip()


def _misma_url(a: str, b: str) -> bool:
    return a.rstrip("/").lower() == b.rstrip("/").lower()


def motivo_no_disponible(negocio_id: str):
    """None si el negocio se puede usar; si no, por qué (es para quien administra el servidor, no para el público).

    Además de que estén sus dos variables, revisa que su base de datos NO sea la misma que la de un
    negocio anterior de la lista: si por un error de copiar y pegar BoloMarket quedara apuntando a la
    base del supermercado, se mezclarían usuarios, productos y caja. En ese caso se bloquea el negocio
    nuevo (con aviso en el registro del servidor) y el original sigue funcionando."""
    negocio = NEGOCIOS[negocio_id]
    url = _valor_de_entorno(negocio["env_url"])
    llave = _valor_de_entorno(negocio["env_key"])
    faltan = [nombre for nombre, valor in ((negocio["env_url"], url), (negocio["env_key"], llave)) if not valor]
    if faltan:
        return "faltan las variables " + " y ".join(faltan)
    for otro_id, otro in NEGOCIOS.items():
        if otro_id == negocio_id:
            break   # solo se compara con los anteriores: el original nunca se bloquea por culpa de uno nuevo
        otra_url = _valor_de_entorno(otro["env_url"])
        if otra_url and _misma_url(url, otra_url):
            return (f"{negocio['env_url']} apunta a la MISMA base de datos que {otro['env_url']} "
                    f"({otro['nombre']}); cada negocio necesita su propio proyecto de Supabase")
    return None


def credenciales(negocio_id: str):
    """(url, llave) de la base de datos del negocio, o None si no se puede usar (ver motivo_no_disponible)."""
    if motivo_no_disponible(negocio_id) is not None:
        return None
    negocio = NEGOCIOS[negocio_id]
    return _valor_de_entorno(negocio["env_url"]), _valor_de_entorno(negocio["env_key"])


def negocio_disponible(negocio_id: str) -> bool:
    return negocio_id in NEGOCIOS and credenciales(negocio_id) is not None


def roles_de_modulo(negocio_id: str, modulo: str) -> tuple:
    return NEGOCIOS[negocio_id]["api"].get(modulo, NADIE)


def funcion_activa(negocio_id: str, funcion: str) -> bool:
    """¿Este negocio tiene prendida esa característica? (ver "funciones" en NEGOCIOS)"""
    return bool(NEGOCIOS[negocio_id].get("funciones", {}).get(funcion))


def tiene_permiso(negocio_id: str, rol: str, permiso: str) -> bool:
    """Acciones puntuales de la caja. Si el negocio no define el permiso, todos pueden (como siempre)."""
    roles = NEGOCIOS[negocio_id].get("permisos", {}).get(permiso)
    return True if roles is None else rol in roles


def venta_con_precios_del_servidor(negocio_id: str) -> bool:
    """¿El servidor pone los precios, promociones y regalos de cada venta, en vez de creerle al navegador?

    Sí cuando el negocio usa promociones, o cuando algún rol no puede cambiar precios o dar descuentos a
    mano (si el navegador pusiera los precios, esas reglas se podrían saltar). El supermercado no cumple
    ninguna de las dos: sigue vendiendo exactamente como siempre."""
    if funcion_activa(negocio_id, "promociones"):
        return True
    return not all(
        tiene_permiso(negocio_id, rol, permiso)
        for rol in TODOS for permiso in ("precio_manual", "descuento_manual")
    )


def config_publica(negocio_id: str, rol: str = None) -> dict:
    """Lo que el frontend necesita saber del negocio (nada secreto)."""
    negocio = NEGOCIOS[negocio_id]
    datos = {
        "id": negocio_id,
        "nombre": negocio["nombre"],
        "slogan": negocio["slogan"],
        "ciudad": negocio["ciudad"],
    }
    if rol is not None:
        datos["pantallas"] = [p for p, roles in negocio["pantallas"].items() if rol in roles]
        datos["funciones"] = {f: bool(v) for f, v in negocio.get("funciones", {}).items()}
        datos["permisos"] = {p: rol in roles for p, roles in negocio.get("permisos", {}).items()}
    return datos


def lista_publica() -> list:
    """Para la pantalla de inicio de sesión: los negocios y si ya se pueden usar."""
    return [{**config_publica(nid), "disponible": negocio_disponible(nid)} for nid in NEGOCIOS]


# ── Negocio activo de la petición en curso ────────────────────────────
# Cada petición HTTP tiene su propio valor (ContextVar), así que dos personas de
# negocios distintos usando el sistema a la vez no se pisan. NO hay valor por
# defecto a propósito: si alguna vez se intenta usar la base de datos sin saber
# de qué negocio es la petición, se corta con un error en lugar de adivinar.
_negocio_activo = ContextVar("negocio_activo")


def fijar_negocio(negocio_id: str):
    return _negocio_activo.set(negocio_id)


def soltar_negocio(marca) -> None:
    try:
        _negocio_activo.reset(marca)
    except ValueError:
        pass  # el contexto ya terminó; no hay nada que restaurar


def negocio_activo_o_none():
    return _negocio_activo.get(None)


def negocio_activo() -> str:
    negocio_id = _negocio_activo.get(None)
    if negocio_id is None:
        raise RuntimeError(
            "No se pudo saber a qué negocio pertenece esta petición. "
            "Inicia sesión de nuevo e inténtalo otra vez."
        )
    return negocio_id


@contextmanager
def usando_negocio(negocio_id: str):
    """Para scripts y pruebas: ejecuta un bloque con un negocio activo."""
    marca = fijar_negocio(negocio_id)
    try:
        yield
    finally:
        soltar_negocio(marca)


# ── Textos del negocio activo (PDF y Excel) ───────────────────────────
def nombre_negocio() -> str:
    return NEGOCIOS[negocio_activo()]["nombre"]


def textos_pdf() -> dict:
    """Nombre, pie y colores para PDF y Excel del negocio activo.
    Los PDF usan la fuente básica de fpdf, que no tiene acentos: por eso los textos van aparte."""
    return NEGOCIOS[negocio_activo()]["pdf"]
