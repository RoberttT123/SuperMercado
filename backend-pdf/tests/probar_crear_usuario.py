"""
Prueba automática de crear_usuario.py (el programa que crea el primer usuario de un negocio).

NO toca ninguna base de datos real ni pide nada por teclado: reemplaza Supabase por una base
de mentira y escribe las contraseñas "a mano" desde aquí. Comprueba que:

  1. crea usuarios con la contraseña cifrada (la que luego acepta el login) y el rol pedido;
  2. si el usuario ya existe pide confirmación, y cambia solo lo que corresponde;
  3. rechaza contraseñas malas y no escribe nada si no se logra una buena;
  4. no hace nada si el negocio no está configurado o apunta a la base de otro;
  5. explica los errores de la base en palabras que se puedan arreglar;
  6. NUNCA muestra la contraseña, su versión cifrada ni las llaves.

Se corre desde la carpeta backend-pdf:   python tests/probar_crear_usuario.py
"""
import contextlib
import io
import os
import sys

# ── Entorno de mentira: va ANTES de importar nada de la app ───────────
os.environ.pop("RENDER", None)
os.environ["SECRET_KEY"] = "clave-solo-para-pruebas-" + "x" * 24
os.environ["SUPABASE_URL"] = "https://cori.invalid"
os.environ["SUPABASE_KEY"] = "eyJhbGciOiJIUzI1NiJ9.LLAVE-SECRETA-CORI-12345.firma-falsa"        # con forma de llave real: el cliente de
os.environ["SUPABASE_URL_BOLOMARKET"] = "https://bolomarket.invalid"                           # Supabase revisa que lo parezca
os.environ["SUPABASE_KEY_BOLOMARKET"] = "eyJhbGciOiJIUzI1NiJ9.LLAVE-SECRETA-BOLO-67890.firma-falsa"

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import crear_usuario as cu  # noqa: E402
from app.core.security import verify_password  # noqa: E402

LLAVES = ("LLAVE-SECRETA-CORI-12345", "LLAVE-SECRETA-BOLO-67890")


# ── Base de datos de mentira ──────────────────────────────────────────
class Respuesta:
    def __init__(self, data):
        self.data = data


class Consulta:
    def __init__(self, base):
        self.base, self.op, self.filtro, self.valores = base, "select", {}, None

    def select(self, columnas="*"):
        self.op = "select"
        return self

    def insert(self, valores):
        self.op, self.valores = "insert", dict(valores)
        return self

    def update(self, valores):
        self.op, self.valores = "update", dict(valores)
        return self

    def eq(self, columna, valor):
        self.filtro[columna] = valor
        return self

    def execute(self):
        return self.base.ejecutar(self)


class BaseFalsa:
    def __init__(self, filas=None):
        self.filas = [dict(f) for f in (filas or [])]
        self.fallo = None            # excepción que se lanza al consultar
        self.fallo_al_escribir = None
        self.escrituras = []         # lo que se intentó insertar/actualizar

    def table(self, nombre):
        assert nombre == "usuarios", f"tabla inesperada: {nombre}"
        return Consulta(self)

    def ejecutar(self, q):
        if self.fallo:
            raise self.fallo
        coincidentes = [f for f in self.filas if all(f.get(k) == v for k, v in q.filtro.items())]
        if q.op == "select":
            return Respuesta([dict(f) for f in coincidentes])
        if self.fallo_al_escribir:
            raise self.fallo_al_escribir
        self.escrituras.append((q.op, dict(q.valores)))
        if q.op == "insert":
            self.filas.append(dict(q.valores))
            return Respuesta([dict(q.valores)])
        for f in coincidentes:
            f.update(q.valores)
        return Respuesta([dict(f) for f in coincidentes])


class ErrorDePostgrest(Exception):
    """Parecido al APIError que lanza supabase-py: trae .code y .message"""
    def __init__(self, code, message):
        super().__init__(message)
        self.code, self.message = code, message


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


BASES = {}


def correr(argv, claves=(), respuestas=(), base_cori=None, base_bolo=None, fabrica=None):
    """Ejecuta el programa con una base de mentira y contraseñas/respuestas escritas desde aquí.
    Devuelve (código de salida, todo lo que imprimió, las dos bases)."""
    BASES["cori"] = base_cori if base_cori is not None else BaseFalsa()
    BASES["bolomarket"] = base_bolo if base_bolo is not None else BaseFalsa()
    claves, respuestas = list(claves), list(respuestas)
    pedidos = []

    def pedir_oculto(texto):
        pedidos.append(texto)
        if not claves:
            raise AssertionError("el programa pidió más contraseñas de las previstas: " + texto)
        return claves.pop(0)

    def preguntar(texto):
        pedidos.append(texto)
        if not respuestas:
            raise AssertionError("el programa hizo más preguntas de las previstas: " + texto)
        return respuestas.pop(0)

    cu.db_de = fabrica or (lambda negocio: BASES[negocio])
    cu._pedir_oculto, cu._preguntar = pedir_oculto, preguntar
    salida = io.StringIO()
    with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(io.StringIO()):
        try:
            codigo = cu.main(argv)
        except SystemExit as e:          # argparse sale así cuando los argumentos están mal
            codigo = e.code
    return codigo, salida.getvalue(), BASES, pedidos, claves, respuestas


def sin_secretos(texto, *secretos):
    return not any(s and s in texto for s in secretos) and not any(l in texto for l in LLAVES) and "$2b$" not in texto and "$2a$" not in texto


# ══════════════════════════════════════════════════════════════════════
print("\n1) Crear el primer usuario")
BUENA = "Buena-Clave-2026"
codigo, salida, bases, pedidos, _, _ = correr(["bolomarket", "admin"], claves=[BUENA, BUENA])
fila = bases["bolomarket"].filas[0] if bases["bolomarket"].filas else {}
comprobar("termina bien (código 0)", codigo == 0, f"{codigo}\n{salida}")
comprobar("crea exactamente un usuario, en la base de BoloMarket", len(bases["bolomarket"].filas) == 1 and fila.get("username") == "admin")
comprobar("…y nada en la base del supermercado", bases["cori"].filas == [] and bases["cori"].escrituras == [])
comprobar("sin --rol, el rol es admin", fila.get("role") == "admin")
comprobar("guarda solo username, role y hashed_password", set(fila) == {"username", "role", "hashed_password"}, str(sorted(fila)))
comprobar("la contraseña queda cifrada (bcrypt) y NO en texto claro", fila.get("hashed_password", "").startswith("$2") and fila.get("hashed_password") != BUENA)
comprobar("el login (verify_password) acepta la contraseña", bool(fila) and verify_password(BUENA, fila["hashed_password"]))
comprobar("…y rechaza otra contraseña", bool(fila) and not verify_password("otra-clave-xyz", fila["hashed_password"]))
comprobar("pide la contraseña dos veces", len(pedidos) == 2)
comprobar("nunca imprime la contraseña, el cifrado ni las llaves", sin_secretos(salida, BUENA, fila.get("hashed_password")), salida)
comprobar("dice qué pantallas verá el usuario", "dashboard" in salida and "historial" in salida, salida)
comprobar("muestra el servidor (sin llave) para confirmar el destino", "bolomarket.invalid" in salida and "cori.invalid" not in salida, salida)

codigo, salida, bases, *_ = correr(["bolomarket", "maria", "--rol", "cajero"], claves=[BUENA, BUENA])
comprobar("--rol cajero crea un cajero", codigo == 0 and bases["bolomarket"].filas[0]["role"] == "cajero")
comprobar("…y las pantallas del cajero de BoloMarket no incluyen dashboard", "dashboard" not in salida and "pos" in salida, salida)
codigo, salida, bases, *_ = correr(["bolomarket", "vera", "--rol", "vendedor"], claves=[BUENA, BUENA])
comprobar("vendedor de BoloMarket: solo ve clientes", codigo == 0 and "clientes" in salida and "pos" not in salida, salida)
codigo, salida, bases, *_ = correr(["cori", "beto", "--rol", "vendedor"], claves=[BUENA, BUENA])
comprobar("también sirve para el supermercado (y lo escribe en SU base)", codigo == 0 and len(bases["cori"].filas) == 1 and bases["bolomarket"].filas == [])
comprobar("el nombre de usuario se recorta (espacios de más)", correr(["bolomarket", "  admin2  "], claves=[BUENA, BUENA])[2]["bolomarket"].filas[0]["username"] == "admin2")

# ══════════════════════════════════════════════════════════════════════
print("\n2) Si el usuario ya existe")
existente = BaseFalsa([{"username": "admin", "role": "admin", "hashed_password": "VIEJO"}])
codigo, salida, bases, pedidos, _, _ = correr(["bolomarket", "admin"], respuestas=["n"], base_bolo=existente)
comprobar("avisa que ya existe y, si respondes que no, no cambia nada", codigo == 0 and "ya existe" in salida and existente.escrituras == [] and existente.filas[0]["hashed_password"] == "VIEJO", salida)

existente = BaseFalsa([{"username": "admin", "role": "admin", "hashed_password": "VIEJO"}])
codigo, salida, *_ = correr(["bolomarket", "admin"], respuestas=[""], base_bolo=existente)
comprobar("responder con Enter equivale a NO", codigo == 0 and existente.escrituras == [])

existente = BaseFalsa([{"username": "admin", "role": "admin", "hashed_password": "VIEJO"}])
codigo, salida, *_ = correr(["bolomarket", "admin"], claves=["Nueva-Clave-2027", "Nueva-Clave-2027"], respuestas=["s"], base_bolo=existente)
fila = existente.filas[0]
comprobar("si dices que sí, cambia la contraseña", codigo == 0 and verify_password("Nueva-Clave-2027", fila["hashed_password"]), salida)
comprobar("…sin tocar el rol cuando no se pidió --rol", fila["role"] == "admin" and existente.escrituras == [("update", {"hashed_password": fila["hashed_password"]})])
comprobar("…y sin imprimir secretos", sin_secretos(salida, "Nueva-Clave-2027", fila["hashed_password"]), salida)

existente = BaseFalsa([{"username": "ana", "role": "cajero", "hashed_password": "VIEJO"}])
codigo, salida, bases, pedidos, *_ = correr(["bolomarket", "ana", "--rol", "admin", "--si"], claves=["Nueva-Clave-2027", "Nueva-Clave-2027"], base_bolo=existente)
comprobar("--si omite la pregunta; con --rol cambia también el rol", codigo == 0 and existente.filas[0]["role"] == "admin" and all("[s/N]" not in p for p in pedidos), salida)

existente = BaseFalsa([{"username": "ana", "role": "cajero", "hashed_password": "VIEJO"}])
codigo, salida, bases, pedidos, *_ = correr(["bolomarket", "ana", "--rol", "admin"], respuestas=["n"], base_bolo=existente)
comprobar("la pregunta avisa del cambio de rol", "de rol 'cajero' a 'admin'" in pedidos[0], pedidos[0])

duplicados = BaseFalsa([{"username": "x", "role": "admin", "hashed_password": "a"}, {"username": "x", "role": "cajero", "hashed_password": "b"}])
codigo, salida, *_ = correr(["bolomarket", "x"], claves=[], base_bolo=duplicados)
comprobar("si hay dos usuarios con el mismo nombre, no adivina cuál cambiar", codigo == 1 and duplicados.escrituras == [] and "2 usuarios" in salida, salida)

# ══════════════════════════════════════════════════════════════════════
print("\n3) Contraseñas que no sirven")
codigo, salida, bases, pedidos, *_ = correr(["bolomarket", "admin"], claves=["corta", "Buena-Clave-2026", "Buena-Clave-2026"])
comprobar("una contraseña corta se rechaza y se vuelve a pedir", codigo == 0 and "al menos 8" in salida and len(bases["bolomarket"].filas) == 1, salida)
codigo, salida, bases, *_ = correr(["bolomarket", "admin"], claves=[BUENA, "otra-distinta-1", BUENA, BUENA])
comprobar("si no coinciden, se vuelve a pedir", codigo == 0 and "No coinciden" in salida and len(bases["bolomarket"].filas) == 1, salida)
codigo, salida, bases, *_ = correr(["bolomarket", "admin"], claves=["corta", "corta", "12345678"])
comprobar("tres intentos malos: no escribe nada y termina con error", codigo == 1 and bases["bolomarket"].filas == [] and bases["bolomarket"].escrituras == [], salida)
for mala, motivo in (("a" * 80, "demasiado larga"), ("ñ" * 40, "demasiado larga"), (" espacios-al-borde ", "espacios"), ("ADMIN-admin"[:5] + "xyz", None), ("Password", "más usadas")):
    problema = cu.problema_de_clave(mala, "admin")
    if motivo:
        comprobar(f"rechaza {mala[:12]!r}… ({motivo})", problema is not None and motivo in problema, str(problema))
comprobar("rechaza una contraseña igual al usuario", cu.problema_de_clave("administrador-1", "administrador-1") is not None)
comprobar("acepta una contraseña razonable con tildes", cu.problema_de_clave("Contraseña-Fuerte-9", "admin") is None)
codigo, salida, bases, *_ = correr(["bolomarket", "admin"], claves=["Contraseña-Fuerte-9", "Contraseña-Fuerte-9"])
comprobar("…y la guarda sin problemas", codigo == 0 and verify_password("Contraseña-Fuerte-9", bases["bolomarket"].filas[0]["hashed_password"]))
codigo, salida, bases, *_ = correr(["bolomarket", "   "])
comprobar("un nombre de usuario vacío se rechaza", codigo == 1 and bases["bolomarket"].escrituras == [])

# ══════════════════════════════════════════════════════════════════════
print("\n4) Negocio sin configurar o mal configurado")
llave = os.environ.pop("SUPABASE_KEY_BOLOMARKET")
codigo, salida, bases, pedidos, *_ = correr(["bolomarket", "admin"])
comprobar("sin variables: no hace nada y dice cuál falta (solo su nombre)",
          codigo == 1 and "SUPABASE_KEY_BOLOMARKET" in salida and pedidos == [] and bases["bolomarket"].escrituras == [], salida)
comprobar("…sin mostrar ningún valor", sin_secretos(salida))
os.environ["SUPABASE_KEY_BOLOMARKET"] = llave

url = os.environ["SUPABASE_URL_BOLOMARKET"]
os.environ["SUPABASE_URL_BOLOMARKET"] = os.environ["SUPABASE_URL"]
codigo, salida, bases, pedidos, *_ = correr(["bolomarket", "admin"])
comprobar("si BoloMarket apunta a la base del supermercado: se niega",
          codigo == 1 and "MISMA base" in salida and pedidos == [] and bases["bolomarket"].escrituras == [] and bases["cori"].escrituras == [], salida)
os.environ["SUPABASE_URL_BOLOMARKET"] = url

codigo, salida, *_ = correr(["fantasma", "admin"])
comprobar("un negocio que no existe lo rechaza el propio programa", codigo == 2)
codigo, salida, *_ = correr(["bolomarket", "admin", "--rol", "jefe"])
comprobar("un rol que no existe se rechaza", codigo == 2)

# ══════════════════════════════════════════════════════════════════════
print("\n5) Errores de la base, explicados")
casos = (
    ("tabla inexistente (falta clonar el esquema)", ErrorDePostgrest("PGRST205", "Could not find the table 'public.usuarios' in the schema cache"), "clonar_esquema.sql"),
    ("tabla inexistente (código de Postgres)", ErrorDePostgrest("42P01", 'relation "public.usuarios" does not exist'), "clonar_esquema.sql"),
    ("sin permiso (llave anon)", ErrorDePostgrest("42501", "permission denied for table usuarios"), "service_role"),
    ("llave inválida", ErrorDePostgrest("", "Invalid API key"), "no es válida"),
    ("sin internet / dirección mal escrita", OSError("[Errno -2] Name or service not known"), "No pude conectar"),
    ("proyecto pausado o lento", type("ReadTimeout", (Exception,), {})("timed out"), "pausado"),
)
for descripcion, error, esperado in casos:
    base = BaseFalsa()
    base.fallo = error
    codigo, salida, bases, pedidos, *_ = correr(["bolomarket", "admin"], base_bolo=base)
    comprobar(f"{descripcion}: termina con error y lo explica", codigo == 1 and esperado in salida and pedidos == [], salida)
    comprobar("   …sin mostrar llaves", sin_secretos(salida))

base = BaseFalsa()
base.fallo_al_escribir = ErrorDePostgrest("23514", 'new row for relation "usuarios" violates check constraint "usuarios_role_check"')
codigo, salida, *_ = correr(["bolomarket", "admin"], claves=[BUENA, BUENA], base_bolo=base)
comprobar("si falla al guardar lo dice y termina con error", codigo == 1 and "No se pudo guardar" in salida and "usuarios_role_check" in salida, salida)
comprobar("   …sin mostrar la contraseña ni el cifrado", sin_secretos(salida, BUENA))

class BaseQueNoConfirma(BaseFalsa):
    def ejecutar(self, q):
        r = super().ejecutar(q)
        return Respuesta([]) if q.op in ("insert", "update") else r

codigo, salida, *_ = correr(["bolomarket", "admin"], claves=[BUENA, BUENA], base_bolo=BaseQueNoConfirma())
comprobar("si la base no confirma el guardado, no dice que salió bien", codigo == 1 and "no confirmó" in salida and "✓" not in salida, salida)

# ══════════════════════════════════════════════════════════════════════
print("\n6) Con el cliente real de Supabase (solo la red es de mentira)")
import json  # noqa: E402

import httpx  # noqa: E402
from supabase import create_client  # noqa: E402
from supabase.lib.client_options import SyncClientOptions  # noqa: E402

PETICIONES, TABLA = [], []


def red_falsa(peticion):
    """Hace de PostgREST: contesta como lo haría la base de datos y anota qué se le pidió."""
    cuerpo = peticion.content.decode() if peticion.content else ""
    PETICIONES.append({"metodo": peticion.method, "host": peticion.url.host, "ruta": peticion.url.path,
                       "params": dict(peticion.url.params), "cuerpo": cuerpo, "cabeceras": dict(peticion.headers)})
    nombre = peticion.url.params.get("username", "")[3:]
    if peticion.method == "GET":
        return httpx.Response(200, json=[{"username": u["username"], "role": u["role"]} for u in TABLA if u["username"] == nombre])
    if peticion.method == "POST":
        fila = json.loads(cuerpo)
        TABLA.append(fila)
        return httpx.Response(201, json=[fila])
    if peticion.method == "PATCH":
        tocadas = []
        for u in TABLA:
            if u["username"] == nombre:
                u.update(json.loads(cuerpo))
                tocadas.append(dict(u))
        return httpx.Response(200, json=tocadas)
    return httpx.Response(405)


def cliente_real(negocio):
    url, llave = cu.credenciales(negocio)
    return create_client(url, llave, options=SyncClientOptions(httpx_client=httpx.Client(transport=httpx.MockTransport(red_falsa), http2=False)))


codigo, salida, *_ = correr(["bolomarket", "admin"], claves=[BUENA, BUENA], fabrica=cliente_real)
envios = [(p["metodo"], p["ruta"]) for p in PETICIONES]
comprobar("crear: primero busca al usuario y luego lo inserta", codigo == 0 and envios == [("GET", "/rest/v1/usuarios"), ("POST", "/rest/v1/usuarios")], f"{codigo} {envios}\n{salida}")
comprobar("…todo va solo al servidor de BoloMarket", {p["host"] for p in PETICIONES} == {"bolomarket.invalid"})
comprobar("…la búsqueda filtra por el nombre exacto", PETICIONES[0]["params"].get("username") == "eq.admin", str(PETICIONES[0]["params"]))
comprobar("…lo insertado trae solo username, role y hashed_password", set(json.loads(PETICIONES[1]["cuerpo"])) == {"username", "role", "hashed_password"})
comprobar("…y la contraseña guardada es la que acepta el login", len(TABLA) == 1 and verify_password(BUENA, TABLA[0]["hashed_password"]))
comprobar("…la llave viaja en la cabecera, no se imprime", "apikey" in PETICIONES[1]["cabeceras"] and sin_secretos(salida, BUENA, TABLA[0]["hashed_password"]), salida)

PETICIONES.clear()
codigo, salida, *_ = correr(["bolomarket", "admin"], claves=["Otra-Clave-2027", "Otra-Clave-2027"], respuestas=["s"], fabrica=cliente_real)
envios = [(p["metodo"], p["ruta"]) for p in PETICIONES]
comprobar("actualizar: busca y luego modifica solo a ese usuario", codigo == 0 and envios == [("GET", "/rest/v1/usuarios"), ("PATCH", "/rest/v1/usuarios")] and PETICIONES[1]["params"].get("username") == "eq.admin", f"{codigo} {envios}\n{salida}")
comprobar("…cambia únicamente la contraseña", set(json.loads(PETICIONES[1]["cuerpo"])) == {"hashed_password"} and verify_password("Otra-Clave-2027", TABLA[0]["hashed_password"]))

# ══════════════════════════════════════════════════════════════════════
print()
if fallos:
    print(f"❌ {len(fallos)} de {pruebas} comprobaciones fallaron:")
    for f in fallos:
        print("   -", f)
    sys.exit(1)
print(f"✅ Las {pruebas} comprobaciones pasaron: crear_usuario.py hace lo que dice y no revela secretos.")
