#!/usr/bin/env python3
"""
Crea un usuario (o le cambia la contraseña) en la base de datos de un negocio.

Sirve sobre todo para crear el PRIMER administrador de un negocio nuevo: su base de
datos empieza vacía, sin usuarios, así que todavía nadie podría iniciar sesión.

    cd backend-pdf
    source venv/bin/activate                           # (en Windows: venv\\Scripts\\activate)
    python crear_usuario.py bolomarket admin           # crea "admin" (rol admin) en BoloMarket
    python crear_usuario.py bolomarket maria --rol cajero
    python crear_usuario.py cori beto --rol vendedor
    python crear_usuario.py bolomarket admin           # si ya existe, ofrece cambiarle la contraseña

La contraseña se escribe por teclado: no se ve al escribirla, no queda en el historial de la
terminal y se guarda cifrada (igual que la comprueba el login). Este programa nunca la muestra
ni la guarda en ningún archivo.

Usa el .env de esta misma carpeta: SUPABASE_URL_<NEGOCIO> y SUPABASE_KEY_<NEGOCIO>
(la llave "Secret" del proyecto de ese negocio: empieza con sb_secret_).
"""
import argparse
import getpass
import sys
from urllib.parse import urlparse

from app.negocios import NEGOCIOS, TODOS, ADMIN, config_publica, credenciales, motivo_no_disponible
from app.core.security import get_password_hash
from app.supabase_client import db_de

CLAVE_MINIMA = 8
CLAVE_MAXIMA_BYTES = 72          # límite de bcrypt: lo que pase de ahí ni siquiera se tomaría en cuenta
INTENTOS_DE_CLAVE = 3
CLAVES_COMUNES = {
    "12345678", "123456789", "1234567890", "11111111", "00000000", "password", "contrasena",
    "contraseña", "qwertyui", "qwerty123", "admin123", "administrador", "iloveyou", "abcd1234",
}


# ── Entrada del teclado (se separan para poder probar el programa sin teclado) ──────────────
def _pedir_oculto(texto: str) -> str:
    return getpass.getpass(texto)


def _preguntar(texto: str) -> str:
    return input(texto)


def _confirmar(pregunta: str) -> bool:
    return _preguntar(f"{pregunta} [s/N]: ").strip().lower() in ("s", "si", "sí", "y", "yes")


# ── Contraseña ─────────────────────────────────────────────────────────────────────────────
def problema_de_clave(clave: str, username: str):
    """None si la contraseña sirve; si no, el motivo en palabras."""
    if len(clave) < CLAVE_MINIMA:
        return f"Debe tener al menos {CLAVE_MINIMA} caracteres."
    if len(clave.encode("utf-8")) > CLAVE_MAXIMA_BYTES:
        return f"Es demasiado larga (el máximo son {CLAVE_MAXIMA_BYTES} bytes, unos {CLAVE_MAXIMA_BYTES} caracteres sin tildes)."
    if clave != clave.strip():
        return "No puede empezar ni terminar con espacios."
    if clave.lower() == username.lower():
        return "No puede ser igual al nombre de usuario."
    if clave.lower() in CLAVES_COMUNES:
        return "Es una de las contraseñas más usadas; elige otra."
    return None


def pedir_clave(nombre_negocio: str, username: str):
    """Pide la contraseña dos veces. Devuelve None si no se logró en INTENTOS_DE_CLAVE intentos."""
    for _ in range(INTENTOS_DE_CLAVE):
        clave = _pedir_oculto(f"Contraseña para '{username}' en {nombre_negocio} (no se ve al escribir): ")
        problema = problema_de_clave(clave, username)
        if problema:
            print(f"  ✗ {problema}")
            continue
        if _pedir_oculto("Repite la contraseña: ") != clave:
            print("  ✗ No coinciden. Prueba de nuevo.")
            continue
        return clave
    return None


# ── Errores de la base de datos, en palabras que se puedan arreglar ────────────────────────
def explicar_error(error: Exception, negocio_id: str) -> str:
    datos = NEGOCIOS[negocio_id]
    nombre = datos["nombre"]
    codigo = str(getattr(error, "code", "") or "")
    mensaje = str(getattr(error, "message", "") or error)
    bajo = mensaje.lower()
    nombre_de_la_clase = type(error).__name__

    if codigo in ("PGRST205", "42P01") or "could not find the table" in bajo or ("relation" in bajo and "does not exist" in bajo):
        return (f"No encuentro la tabla 'usuarios' en la base de datos de {nombre}. "
                f"¿Ya ejecutaste sql/clonar_esquema.sql en ese proyecto de Supabase?")
    if codigo == "42501" or "permission denied" in bajo:
        return (f"La base de datos de {nombre} rechazó el acceso. Revisa que {datos['env_key']} sea la llave "
                f"'secret' (sb_secret_…; 'service_role' en proyectos antiguos) de ESE proyecto, no la 'publishable' ni la 'anon'.")
    if "invalid api key" in bajo or "invalid jwt" in bajo or codigo.startswith("PGRST30"):
        return (f"La llave {datos['env_key']} no es válida para ese proyecto. Cópiala de nuevo desde "
                f"Project Settings → API Keys (la 'Secret key', que empieza con sb_secret_).")
    if (nombre_de_la_clase in ("ConnectError", "ConnectTimeout", "ReadTimeout", "ConnectionError", "TimeoutException", "gaierror")
            or any(p in bajo for p in ("getaddrinfo", "name or service not known", "nodename nor servname",
                                       "connection refused", "timed out", "network is unreachable"))):
        return (f"No pude conectar con la base de datos de {nombre}. Revisa que {datos['env_url']} sea la dirección "
                f"del proyecto (sin errores al pegarla), tu conexión a internet y que el proyecto de Supabase no esté pausado.")
    return mensaje or nombre_de_la_clase


# ── Programa ───────────────────────────────────────────────────────────────────────────────
def _argumentos(argv):
    ap = argparse.ArgumentParser(
        prog="crear_usuario.py",
        description="Crea un usuario, o le cambia la contraseña si ya existe, en la base de datos de un negocio.",
        epilog="La contraseña se pide por teclado (no se muestra ni se guarda en ningún archivo).",
    )
    ap.add_argument("negocio", choices=list(NEGOCIOS), help="negocio donde se crea el usuario: " + ", ".join(NEGOCIOS))
    ap.add_argument("usuario", help="nombre con el que inicia sesión (distingue mayúsculas de minúsculas)")
    ap.add_argument("--rol", choices=list(TODOS), default=None,
                    help="rol del usuario (si se omite: admin al crear; si ya existe, conserva el que tiene)")
    ap.add_argument("--si", action="store_true", help="no pedir confirmación al cambiar la contraseña de un usuario que ya existe")
    return ap.parse_args(argv)


def _pantallas(negocio_id: str, rol: str) -> str:
    pantallas = config_publica(negocio_id, rol)["pantallas"]
    return ", ".join(pantallas) if pantallas else "ninguna"


def main(argv=None) -> int:
    args = _argumentos(argv)
    negocio_id = args.negocio
    datos = NEGOCIOS[negocio_id]
    nombre = datos["nombre"]

    motivo = motivo_no_disponible(negocio_id)
    if motivo:
        print(f"✗ {nombre} todavía no está listo: {motivo}.")
        print("  Define esas variables en backend-pdf/.env (y en Render) y vuelve a ejecutar este programa.")
        return 1

    username = args.usuario.strip()
    if not username:
        print("✗ El nombre de usuario no puede estar vacío.")
        return 1

    host = urlparse(credenciales(negocio_id)[0]).netloc
    print(f"Negocio: {nombre}   ·   Base de datos: {host}")

    try:
        db = db_de(negocio_id)
        existentes = db.table("usuarios").select("username, role").eq("username", username).execute().data or []
    except Exception as error:
        print(f"✗ {explicar_error(error, negocio_id)}")
        return 1

    if len(existentes) > 1:
        print(f"✗ En la base de {nombre} hay {len(existentes)} usuarios llamados '{username}'; no sé cuál cambiar. Revísalo en Supabase (Table Editor → usuarios).")
        return 1

    if existentes:
        rol_actual = existentes[0].get("role")
        rol = args.rol or rol_actual
        print(f"El usuario '{username}' ya existe en {nombre} (rol: {rol_actual}).")
        if not args.si:
            cambio_de_rol = f" y pasará de rol '{rol_actual}' a '{rol}'" if rol != rol_actual else ""
            if not _confirmar(f"¿Cambiarle la contraseña{cambio_de_rol}?"):
                print("No se cambió nada.")
                return 0
    else:
        rol = args.rol or ADMIN
        print(f"Se creará el usuario '{username}' con rol '{rol}'.")

    try:
        clave = pedir_clave(nombre, username)
    except (KeyboardInterrupt, EOFError):
        print("\nCancelado: no se cambió nada.")
        return 1
    if clave is None:
        print(f"✗ No se logró una contraseña válida en {INTENTOS_DE_CLAVE} intentos. No se cambió nada.")
        return 1

    cifrada = get_password_hash(clave)
    try:
        if existentes:
            cambios = {"hashed_password": cifrada}
            if rol != existentes[0].get("role"):
                cambios["role"] = rol
            resultado = db.table("usuarios").update(cambios).eq("username", username).execute()
        else:
            resultado = db.table("usuarios").insert(
                {"username": username, "role": rol, "hashed_password": cifrada}
            ).execute()
    except Exception as error:
        print(f"✗ No se pudo guardar: {explicar_error(error, negocio_id)}")
        return 1

    if not resultado.data:
        print("✗ La base no confirmó el cambio. Revisa en Supabase (Table Editor → usuarios) si quedó guardado.")
        return 1

    print(f"✓ Usuario '{username}' {'actualizado' if existentes else 'creado'} en {nombre} (rol: {rol}).")
    print(f"  Verá estas pantallas: {_pantallas(negocio_id, rol)}.")
    print(f"  Para entrar: elige «{nombre}» en la pantalla de inicio de sesión y escribe '{username}' y la contraseña.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nCancelado.")
        sys.exit(1)
