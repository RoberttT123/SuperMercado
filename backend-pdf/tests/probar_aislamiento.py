"""
Prueba automática de la separación entre negocios.

NO usa las bases de datos reales: reemplaza Supabase por bases de mentira (una
por negocio) y comprueba, con la app de verdad, que:

  1. cada login se valida solo contra la base del negocio elegido;
  2. una sesión de un negocio nunca lee ni escribe en la base del otro, ni
     siquiera con cientos de peticiones mezcladas al mismo tiempo;
  3. los permisos por rol de cada negocio se cumplen (y que el supermercado
     quedó con las mismas reglas de siempre);
  4. las sesiones viejas (sin negocio) siguen siendo del supermercado;
  5. los PDF salen con el nombre del negocio correcto.

Se corre desde la carpeta backend-pdf:   python tests/probar_aislamiento.py
(Para revisar los PDF hace falta `pip install pypdf`; sin eso esa parte se salta.)
"""
import asyncio
import io
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

# ── Entorno de mentira: va ANTES de importar la app ───────────────────
os.environ.pop("RENDER", None)
os.environ["SECRET_KEY"] = "clave-solo-para-pruebas-" + "x" * 24
os.environ["SUPABASE_URL"] = "https://cori.invalid"
os.environ["SUPABASE_KEY"] = "llave-falsa-cori"
os.environ["SUPABASE_URL_BOLOMARKET"] = "https://bolomarket.invalid"
os.environ["SUPABASE_KEY_BOLOMARKET"] = "llave-falsa-bolomarket"

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import httpx  # noqa: E402
from fastapi import Depends  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from jose import jwt  # noqa: E402

import app.supabase_client as sc  # noqa: E402
from app.core.auth import usuario_actual  # noqa: E402
from app.core.security import ALGORITHM, SECRET_KEY, create_access_token, get_password_hash  # noqa: E402
from app.main import app  # noqa: E402
from app.negocios import NEGOCIOS, negocio_activo_o_none, usando_negocio, textos_pdf  # noqa: E402
from app.supabase_client import supabase  # noqa: E402


# ── Bases de datos de mentira ─────────────────────────────────────────
class ConsultaFalsa:
    def __init__(self, base, tabla):
        self.base, self.tabla, self.filtros, self.operacion = base, tabla, {}, "select"

    def eq(self, columna, valor):
        self.filtros[columna] = valor
        return self

    def insert(self, *a, **k):
        self.operacion = "insert"
        return self

    def update(self, *a, **k):
        self.operacion = "update"
        return self

    def delete(self, *a, **k):
        self.operacion = "delete"
        return self

    def upsert(self, *a, **k):
        self.operacion = "upsert"
        return self

    def __getattr__(self, nombre):          # select, order, limit, in_, gte... → encadenables
        if nombre.startswith("_"):
            raise AttributeError(nombre)
        return lambda *a, **k: self

    def execute(self):
        self.base.registro.append((self.tabla, self.operacion, dict(self.filtros)))
        datos = self.base.resolver(self.tabla, self.operacion, self.filtros)
        return SimpleNamespace(data=datos, count=len(datos))


class BaseFalsa:
    def __init__(self, nombre, usuarios):
        self.nombre, self.usuarios, self.registro = nombre, usuarios, []
        dato = f"dato-de-{nombre}"
        ahora = datetime.now(timezone.utc).isoformat()
        self.filas = {
            "ventas": [{"id": 1, "numero_venta": "V-0001", "caja_id": 1, "fecha": ahora, "subtotal": 100, "descuento": 0,
                        "total": 100, "metodo_pago": "efectivo", "monto_recibido": 100, "cambio": 0, "estado": "completada",
                        "notas": None, "es_credito": False, "cliente_id": None, "clientes": None, "venta_id": 1}],
            "detalle_ventas": [{"id": 1, "venta_id": 1, "producto_id": 1, "cantidad": 2, "precio_unitario": 50,
                                "precio_compra": 30, "subtotal": 100, "productos": {"nombre": dato},
                                "producto_niveles": {"nivel": "unidad"}}],
            "pedidos": [{"id": 1, "numero": "P-0001", "cliente": "Juan", "vendedor": "vero", "fecha": ahora,
                         "estado": "pendiente", "notas": None, "venta_id": 1, "cliente_id": None, "clientes": None}],
            "detalle_pedidos": [{"id": 1, "pedido_id": 1, "producto_id": 1, "cantidad": 2, "precio_venta": 50,
                                 "productos": {"nombre": dato}, "producto_niveles": {"nivel": "unidad"}}],
        }

    def table(self, nombre):
        return ConsultaFalsa(self, nombre)

    def rpc(self, nombre, params=None):
        return ConsultaFalsa(self, f"rpc:{nombre}")

    def resolver(self, tabla, operacion, filtros):
        if operacion != "select":
            return [{"id": 1}]
        if tabla == "usuarios":
            u = self.usuarios.get(filtros.get("username"))
            return [dict(u)] if u else []
        return [dict(f) for f in self.filas.get(tabla, [])] or [{"id": 1, "nombre": f"dato-de-{self.nombre}"}]

    def consultas_a(self, tabla):
        return [r for r in self.registro if r[0] == tabla]


def usuario(nombre, rol, clave):
    return {"id": "x", "username": nombre, "role": rol, "hashed_password": get_password_hash(clave)}


BASES = {}


def _crear_base_falsa(negocio_id):
    usuarios = {
        "cori": {"ana": usuario("ana", "admin", "clave-cori"), "beto": usuario("beto", "cajero", "beto-cori")},
        # "ana" existe en las dos bases, pero con rol y contraseña distintos
        "bolomarket": {"ana": usuario("ana", "cajero", "clave-bolo"), "dueno": usuario("dueno", "admin", "dueno-bolo")},
    }[negocio_id]
    BASES[negocio_id] = BaseFalsa(negocio_id, usuarios)
    return BASES[negocio_id]


def _create_client_falso(url, llave, options=None):
    return _crear_base_falsa("cori" if "cori" in url else "bolomarket")


# Se reemplaza solo la última pieza (crear la conexión): el resto de supabase_client.py,
# incluida la revisión de que el negocio tenga sus variables de entorno, es el de verdad.
sc.create_client = _create_client_falso


# ── Rutas de prueba (solo existen aquí) ───────────────────────────────
@app.get("/_probe_sync")
def _probe_sync(u: dict = Depends(usuario_actual)):
    time.sleep(0.002)
    a = supabase.table("productos").select("*").execute().data[0]["nombre"]
    time.sleep(0.002)
    b = supabase.table("clientes").select("*").execute().data[0]["nombre"]
    return {"negocio": u["negocio"], "a": a, "b": b}


@app.get("/_probe_async")
async def _probe_async(u: dict = Depends(usuario_actual)):
    await asyncio.sleep(0.002)
    a = supabase.table("productos").select("*").execute().data[0]["nombre"]
    await asyncio.sleep(0.002)
    b = supabase.table("clientes").select("*").execute().data[0]["nombre"]
    return {"negocio": u["negocio"], "a": a, "b": b}


# ── Utilidades ────────────────────────────────────────────────────────
fallos, pruebas = [], 0


def comprobar(descripcion, condicion, detalle=""):
    global pruebas
    pruebas += 1
    if condicion:
        print(f"  ✅ {descripcion}")
    else:
        print(f"  ❌ {descripcion}  {detalle}")
        fallos.append(descripcion)


def token(negocio, rol, usuario_="prueba"):
    return create_access_token({"sub": usuario_, "role": rol, "negocio": negocio})


def auth(tok):
    return {"Authorization": f"Bearer {tok}"}


cliente = TestClient(app, raise_server_exceptions=False)
TOK = {"cori": token("cori", "admin"), "bolomarket": token("bolomarket", "admin")}
ROLES = ("admin", "cajero", "vendedor")


# ══════════════════════════════════════════════════════════════════════
print("\n1) Lista de negocios y login")
r = cliente.get("/negocio/lista")
lista = {n["id"]: n for n in r.json()}
comprobar("la lista pública trae los dos negocios", set(lista) == {"cori", "bolomarket"})
comprobar("ambos aparecen disponibles con sus variables definidas", all(n["disponible"] for n in lista.values()))
comprobar("la lista no expone llaves ni urls", "key" not in r.text.lower() and "invalid" not in r.text)

def login(usuario_, clave, negocio=None):
    datos = {"username": usuario_, "password": clave}
    if negocio is not None:
        datos["negocio"] = negocio
    return cliente.post("/auth/login", data=datos)

r = login("ana", "clave-cori", "cori")
comprobar("login correcto en Almacén Cori", r.status_code == 200, r.text)
claims = jwt.decode(r.json()["access_token"], SECRET_KEY, algorithms=[ALGORITHM])
comprobar("el token lleva negocio=cori y rol admin", claims.get("negocio") == "cori" and claims.get("role") == "admin")
comprobar("la respuesta trae la configuración del negocio", r.json()["negocio"]["id"] == "cori" and "dashboard" in r.json()["negocio"]["pantallas"])

r = login("ana", "clave-bolo", "bolomarket")
comprobar("login correcto en BoloMarket (mismo usuario 'ana', otra clave y otro rol)", r.status_code == 200, r.text)
claims = jwt.decode(r.json()["access_token"], SECRET_KEY, algorithms=[ALGORITHM])
comprobar("el token lleva negocio=bolomarket y rol cajero", claims.get("negocio") == "bolomarket" and claims.get("role") == "cajero")
comprobar("el cajero de BoloMarket no ve el dashboard", "dashboard" not in r.json()["negocio"]["pantallas"] and "pos" in r.json()["negocio"]["pantallas"])

comprobar("la clave de Cori NO sirve en BoloMarket", login("ana", "clave-cori", "bolomarket").status_code == 401)
comprobar("la clave de BoloMarket NO sirve en Cori", login("ana", "clave-bolo", "cori").status_code == 401)
comprobar("un usuario de Cori ('beto') no existe en BoloMarket", login("beto", "beto-cori", "bolomarket").status_code == 401)
comprobar("sin indicar negocio, el login es del supermercado (compatibilidad)", login("ana", "clave-cori").status_code == 200)
comprobar("negocio inventado → 400", login("ana", "clave-cori", "otro").status_code == 400)

os.environ.pop("SUPABASE_URL_BOLOMARKET")
sc._clientes.pop("bolomarket", None)
lista = {n["id"]: n for n in cliente.get("/negocio/lista").json()}
comprobar("sin variables de BoloMarket: aparece como no disponible", lista["bolomarket"]["disponible"] is False and lista["cori"]["disponible"] is True)
comprobar("sin variables de BoloMarket: el login responde 503", login("dueno", "dueno-bolo", "bolomarket").status_code == 503)
r = cliente.get("/clientes/", headers=auth(TOK["bolomarket"]))
comprobar("sin variables: una sesión de BoloMarket recibe 503, no datos de otro negocio", r.status_code == 503, f"{r.status_code} {r.text[:120]}")
comprobar("…y el supermercado sigue funcionando", cliente.get("/_probe_sync", headers=auth(TOK["cori"])).status_code == 200)
os.environ["SUPABASE_URL_BOLOMARKET"] = "https://bolomarket.invalid"

# ══════════════════════════════════════════════════════════════════════
print("\n2) Cada petición usa solo la base de su negocio")
for ruta in ("/_probe_sync", "/_probe_async"):
    for negocio in ("cori", "bolomarket"):
        r = cliente.get(ruta, headers=auth(TOK[negocio]))
        j = r.json()
        comprobar(f"{ruta} con sesión de {negocio} lee solo datos de {negocio}",
                  r.status_code == 200 and j["a"] == j["b"] == f"dato-de-{negocio}" and j["negocio"] == negocio, r.text)

def una(i):
    negocio = "cori" if i % 2 == 0 else "bolomarket"
    ruta = "/_probe_async" if i % 3 == 0 else "/_probe_sync"
    j = cliente.get(ruta, headers=auth(TOK[negocio])).json()
    return j.get("a") == j.get("b") == f"dato-de-{negocio}" and j.get("negocio") == negocio

with ThreadPoolExecutor(max_workers=16) as pool:
    resultados = list(pool.map(una, range(400)))
comprobar("400 peticiones mezcladas desde 16 hilos: ninguna cruzó de negocio", all(resultados), f"{resultados.count(False)} cruzadas")


async def en_un_solo_bucle():
    # Igual que en producción: un solo bucle de eventos con muchas peticiones a la vez.
    transporte = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transporte, base_url="http://prueba") as c:
        async def una_async(i):
            negocio = "cori" if i % 2 == 0 else "bolomarket"
            ruta = "/_probe_async" if i % 3 == 0 else "/_probe_sync"
            j = (await c.get(ruta, headers=auth(TOK[negocio]))).json()
            return j.get("a") == j.get("b") == f"dato-de-{negocio}" and j.get("negocio") == negocio
        return await asyncio.gather(*(una_async(i) for i in range(400)))

resultados = asyncio.run(en_un_solo_bucle())
comprobar("400 peticiones simultáneas en un solo bucle (como uvicorn): ninguna cruzó", all(resultados), f"{resultados.count(False)} cruzadas")
comprobar("al terminar no queda ningún negocio 'pegado' en el contexto", negocio_activo_o_none() is None)

try:
    supabase.table("productos").select("*").execute()
    comprobar("usar la base sin saber el negocio debe fallar", False)
except RuntimeError:
    comprobar("usar la base sin saber el negocio falla en vez de adivinar", True)

antes = {k: len(b.registro) for k, b in BASES.items()}
cliente.get("/clientes/")   # sin sesión
comprobar("una petición sin sesión recibe 401 y no toca ninguna base",
          cliente.get("/clientes/").status_code == 401 and {k: len(b.registro) for k, b in BASES.items()} == antes)
falsa = jwt.encode({"sub": "x", "role": "admin", "negocio": "bolomarket", "exp": datetime.now(timezone.utc) + timedelta(hours=1)}, "otra-clave", algorithm=ALGORITHM)
r = cliente.get("/clientes/", headers=auth(falsa))
comprobar("un token firmado con otra clave se rechaza (401) sin tocar bases", r.status_code == 401 and {k: len(b.registro) for k, b in BASES.items()} == antes)
fantasma = jwt.encode({"sub": "x", "role": "admin", "negocio": "fantasma", "exp": datetime.now(timezone.utc) + timedelta(hours=1)}, SECRET_KEY, algorithm=ALGORITHM)
r = cliente.get("/clientes/", headers=auth(fantasma))
comprobar("un token de un negocio que no existe se rechaza (401)", r.status_code == 401 and {k: len(b.registro) for k, b in BASES.items()} == antes)

# ══════════════════════════════════════════════════════════════════════
print("\n3) Sesiones viejas y renovación")
viejo = create_access_token({"sub": "ana", "role": "admin"})      # así eran los tokens antes: sin negocio
r = cliente.get("/negocio/config", headers=auth(viejo))
comprobar("un token viejo (sin negocio) funciona y es del supermercado", r.status_code == 200 and r.json()["id"] == "cori", r.text)

def token_de_hace_2_horas(negocio, usuario_, rol):
    carga = {"sub": usuario_, "role": rol, "exp": datetime.now(timezone.utc) + timedelta(hours=10)}
    if negocio:
        carga["negocio"] = negocio
    return jwt.encode(carga, SECRET_KEY, algorithm=ALGORITHM)

antes = {k: len(b.consultas_a("usuarios")) for k, b in BASES.items()}
r = cliente.get("/negocio/config", headers=auth(token_de_hace_2_horas("bolomarket", "dueno", "admin")))
nuevo = jwt.decode(r.headers["X-Nuevo-Token"], SECRET_KEY, algorithms=[ALGORITHM]) if "X-Nuevo-Token" in r.headers else {}
despues = {k: len(b.consultas_a("usuarios")) for k, b in BASES.items()}
comprobar("la renovación de una sesión de BoloMarket conserva el negocio", nuevo.get("negocio") == "bolomarket", r.text)
comprobar("…y relee el usuario SOLO de la base de BoloMarket",
          despues["bolomarket"] == antes["bolomarket"] + 1 and despues["cori"] == antes["cori"])

r = cliente.get("/negocio/config", headers=auth(token_de_hace_2_horas(None, "ana", "admin")))
nuevo = jwt.decode(r.headers["X-Nuevo-Token"], SECRET_KEY, algorithms=[ALGORITHM]) if "X-Nuevo-Token" in r.headers else {}
comprobar("al renovar una sesión vieja, queda marcada como del supermercado", nuevo.get("negocio") == "cori", r.text)

# ══════════════════════════════════════════════════════════════════════
print("\n4) Permisos por rol")
RUTAS = {
    "dashboard": "/dashboard/resumen", "caja": "/caja/activa", "ventas": "/ventas/",
    "reportes": "/reportes/stock-critico", "proveedores": "/proveedores/", "categorias": "/categorias/",
    "inventario": "/inventario/productos", "clientes": "/clientes/", "pedidos": "/pedidos/",
    "historial": "/historial/usuarios",
    "pedidos_vendedores": "/pedidos-vendedores/conteo",     # NUEVO: la caja mira los pedidos que toman los vendedores
}
GESTION = {"admin", "cajero"}
REGLAS_DE_SIEMPRE = {      # lo que decía main.py ANTES de tener dos negocios
    "dashboard": GESTION, "caja": GESTION, "ventas": GESTION, "reportes": GESTION, "proveedores": GESTION,
    "categorias": GESTION, "inventario": set(ROLES), "clientes": set(ROLES),
    "pedidos": {"admin", "vendedor"}, "historial": {"admin"},
}
ESPERADO = {"cori": {m: set(r) for m, r in REGLAS_DE_SIEMPRE.items()}}
ESPERADO["cori"]["pedidos_vendedores"] = GESTION          # nuevo: solo admin y cajero (el vendedor no)
ESPERADO["bolomarket"] = {**ESPERADO["cori"], "dashboard": {"admin"}, "pedidos": set(), "pedidos_vendedores": set()}

for negocio in ("cori", "bolomarket"):
    mal = []
    for modulo, ruta in RUTAS.items():
        for rol in ROLES:
            codigo = cliente.get(ruta, headers=auth(token(negocio, rol))).status_code
            permitido = codigo not in (401, 403)
            if permitido != (rol in ESPERADO[negocio][modulo]):
                mal.append(f"{modulo}/{rol}→{codigo}")
    comprobar(f"{negocio}: las {len(RUTAS) * len(ROLES)} combinaciones módulo×rol dan lo esperado", not mal, ", ".join(mal))

comprobar("Cori usa exactamente las reglas que tenía antes (dashboard = admin+cajero)", ESPERADO["cori"]["dashboard"] == GESTION)

for negocio, rol, esperadas in (
    ("cori", "admin", {"dashboard", "caja", "pos", "inventario", "clientes", "reportes", "proveedores", "historial", "pedidos_vendedores"}),
    ("cori", "cajero", {"dashboard", "caja", "pos", "inventario", "clientes", "reportes", "proveedores", "pedidos_vendedores"}),
    ("cori", "vendedor", {"clientes", "pedidos"}),
    ("bolomarket", "admin", {"dashboard", "caja", "pos", "inventario", "clientes", "reportes", "proveedores", "historial", "promociones"}),
    ("bolomarket", "cajero", {"caja", "pos", "inventario", "clientes", "reportes", "proveedores"}),
):
    pantallas = set(cliente.get("/negocio/config", headers=auth(token(negocio, rol))).json().get("pantallas", []))
    comprobar(f"pantallas de {rol} en {negocio}", pantallas == esperadas, f"{sorted(pantallas ^ esperadas)}")

# ══════════════════════════════════════════════════════════════════════
print("\n5) Nombre del negocio en PDF y Excel")
with usando_negocio("cori"):
    comprobar("textos de PDF de Cori", textos_pdf()["titulo"] == "ALMACEN CORI")
with usando_negocio("bolomarket"):
    comprobar("textos de PDF de BoloMarket", textos_pdf()["titulo"] == "BOLOMARKET LICORERIA")

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None
    print("  (salto los PDF: falta `pip install pypdf`)")

if PdfReader:
    def texto_pdf(resp):
        return "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(resp.content)).pages)

    for negocio, titulo, pie in (("cori", "ALMACEN CORI", "Almacen Cori - su tienda de confianza"),
                                 ("bolomarket", "BOLOMARKET LICORERIA", "BoloMarket Licoreria - su licoreria de confianza")):
        r = cliente.get("/ventas/1/pdf", headers=auth(token(negocio, "cajero")))
        ok = r.status_code == 200 and r.headers.get("content-type", "").startswith("application/pdf")
        t = texto_pdf(r) if ok else r.text
        comprobar(f"nota de venta de {negocio}: título, pie y datos de su propia base",
                  ok and titulo in t and pie in t and f"dato-de-{negocio}" in t and "dato-de-" + ("cori" if negocio == "bolomarket" else "bolomarket") not in t,
                  t[:200] if not ok else "")

    r = cliente.get("/pedidos/1/pdf", headers=auth(token("cori", "vendedor")))
    ok = r.status_code == 200
    t = texto_pdf(r) if ok else r.text
    comprobar("hoja de pedido de Cori", ok and "ALMACEN CORI" in t and "Almacen Cori" in t, t[:200] if not ok else "")
    r = cliente.get("/pedidos/1/nota-venta", headers=auth(token("cori", "admin")))
    ok = r.status_code == 200
    t = texto_pdf(r) if ok else r.text
    comprobar("nota de venta de pedido de Cori", ok and "ALMACEN CORI" in t and "Almacen Cori - Su tienda de confianza" in t, t[:200] if not ok else "")

    NEGOCIOS["bolomarket"]["api"]["pedidos"] = ("admin", "vendedor")      # se activa solo dentro de la prueba
    for ruta, buscado in (("/pedidos/1/pdf", "BOLOMARKET LICORERIA"), ("/pedidos/1/nota-venta", "BoloMarket Licoreria - Su licoreria de confianza")):
        r = cliente.get(ruta, headers=auth(token("bolomarket", "admin")))
        ok = r.status_code == 200
        t = texto_pdf(r) if ok else r.text
        comprobar(f"PDF {ruta} con los textos de BoloMarket", ok and buscado in t and "ALMACEN CORI" not in t, t[:200] if not ok else "")
    NEGOCIOS["bolomarket"]["api"]["pedidos"] = ()

# ══════════════════════════════════════════════════════════════════════
print("\n6) Dos negocios nunca pueden compartir la misma base de datos")
from app.negocios import motivo_no_disponible, negocio_disponible  # noqa: E402

comprobar("con una base distinta para cada negocio no hay ningún problema",
          motivo_no_disponible("cori") is None and motivo_no_disponible("bolomarket") is None)

url_bolo = os.environ["SUPABASE_URL_BOLOMARKET"]
sc._clientes.pop("bolomarket", None)
os.environ["SUPABASE_URL_BOLOMARKET"] = os.environ["SUPABASE_URL"] + "/"     # el mismo proyecto de Cori, pegado por error
motivo = motivo_no_disponible("bolomarket")
comprobar("si BoloMarket apunta a la base de Cori queda bloqueado, y el motivo lo dice",
          motivo is not None and "MISMA base" in motivo and "SUPABASE_URL_BOLOMARKET" in motivo, str(motivo))
comprobar("…el motivo no revela ninguna dirección ni llave", "invalid" not in str(motivo) and "llave-falsa" not in str(motivo), str(motivo))
comprobar("…el supermercado (el original) sigue disponible", motivo_no_disponible("cori") is None and negocio_disponible("cori"))
lista = {n["id"]: n for n in cliente.get("/negocio/lista").json()}
comprobar("…en la lista pública BoloMarket aparece como no disponible", lista["bolomarket"]["disponible"] is False and lista["cori"]["disponible"] is True)
comprobar("…el login de BoloMarket responde 503 y no entra a la base de Cori", login("ana", "clave-cori", "bolomarket").status_code == 503)
r = cliente.get("/clientes/", headers=auth(TOK["bolomarket"]))
comprobar("…una sesión de BoloMarket recibe 503 y ningún dato de Cori", r.status_code == 503 and "dato-de-cori" not in r.text, f"{r.status_code} {r.text[:120]}")
comprobar("…el login del supermercado sigue funcionando", login("ana", "clave-cori", "cori").status_code == 200)

os.environ["SUPABASE_URL_BOLOMARKET"] = os.environ["SUPABASE_URL"].upper()      # en mayúsculas sigue siendo la misma base
comprobar("la comparación ignora mayúsculas y la barra final", "MISMA base" in str(motivo_no_disponible("bolomarket")))

os.environ["SUPABASE_URL_BOLOMARKET"] = url_bolo
llave_bolo = os.environ.pop("SUPABASE_KEY_BOLOMARKET")
comprobar("sin la llave, el motivo nombra la variable que falta (solo el nombre)",
          motivo_no_disponible("bolomarket") == "faltan las variables SUPABASE_KEY_BOLOMARKET", str(motivo_no_disponible("bolomarket")))
os.environ["SUPABASE_KEY_BOLOMARKET"] = llave_bolo
sc._clientes.pop("bolomarket", None)
comprobar("al corregir las variables BoloMarket vuelve a estar disponible", negocio_disponible("bolomarket") and motivo_no_disponible("bolomarket") is None)
r = cliente.get("/_probe_sync", headers=auth(TOK["bolomarket"]))
comprobar("…y vuelve a leer solo su propia base", r.status_code == 200 and r.json()["a"] == "dato-de-bolomarket", r.text[:120])

# ══════════════════════════════════════════════════════════════════════
print()
if fallos:
    print(f"❌ {len(fallos)} de {pruebas} comprobaciones fallaron:")
    for f in fallos:
        print("   -", f)
    sys.exit(1)
print(f"✅ Las {pruebas} comprobaciones pasaron: los negocios no se mezclan.")
