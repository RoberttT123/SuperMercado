"""
Compras por fecha («lotes»).

Cada compra que se registra guarda su fecha, su precio de compra y su cantidad (tabla compra_lotes, que crea
sql/lotes_compra.sql). Así, si un producto se compró varias veces a precios distintos, el sistema conoce cada precio:

  · el POS muestra, al buscar un producto, sus compras (fecha, precio de compra y cuántas unidades quedan);
  · cada línea de venta guarda el precio de compra de la compra de la que salió (y anota cuál: detalle_ventas.lote_id).

Cuántas unidades quedan de cada compra NO se guarda: la función lotes_con_saldo (en la base de datos) lo calcula con
las ventas no anuladas y con el stock real del producto, así que anular una venta, ajustar el stock a mano o vender
con una versión anterior de la app nunca descuadran nada.

El stock que no viene de ninguna compra registrada (el que ya había antes, o ingresos a mano) es el «stock anterior»:
se valora con el precio de compra del producto, que es lo que se hacía hasta ahora, y se vende primero.

Todo esto solo funciona en los negocios que lo tienen prendido (funciones.lotes_compra en app/negocios.py) Y cuando la
base de datos ya tiene el SQL instalado. Si falta cualquiera de las dos cosas, la app se comporta exactamente como antes.
"""
import time

from postgrest.exceptions import APIError

from app.core.fechas import texto_fecha
from app.negocios import funcion_activa, negocio_activo_o_none, usando_negocio
from app.supabase_client import supabase

ETIQUETA_BASE = "Stock anterior"
LOTE_BASE = 0          # lote_id del «Stock anterior» (para el POS; en la base de datos esa línea queda con lote_id vacío)

_SEGUNDOS_SI_ESTA = 300     # cuánto se recuerda que el SQL ya está instalado
_SEGUNDOS_SI_FALTA = 20     # cuánto se recuerda que falta (así, al instalarlo, se activa solo en unos segundos)
_estado = {}                # {negocio: (momento, disponible)}


class ErrorDeLote(Exception):
    """Una venta pide una compra que ya no tiene suficientes unidades (o que no existe)."""

    def __init__(self, mensaje: str, status: int = 409):
        super().__init__(mensaje)
        self.status = status


# ── ¿Está encendido? ───────────────────────────────────────────────────
def activos() -> bool:
    """True si el negocio de la petición usa compras por fecha y su base de datos ya tiene el SQL instalado."""
    negocio = negocio_activo_o_none()
    if not negocio or not funcion_activa(negocio, "lotes_compra"):
        return False
    ahora = time.monotonic()
    previo = _estado.get(negocio)
    if previo and ahora - previo[0] < (_SEGUNDOS_SI_ESTA if previo[1] else _SEGUNDOS_SI_FALTA):
        return previo[1]
    try:
        supabase.rpc("lotes_con_saldo", {"p_filtro": {"nivel_ids": []}}).execute()
        disponible = True
    except APIError:
        disponible = False
    except Exception:
        # Sin conexión con la base: no se decide nada nuevo (la propia petición va a fallar por su cuenta)
        return bool(previo and previo[1])
    _estado[negocio] = (ahora, disponible)
    return disponible


def instalado():
    """¿Ya está instalado el SQL de las compras por fecha en la base de este negocio?

    True / False, o None si el negocio no las usa o no se pudo saber (sin conexión con la base).
    Sirve para avisarle al administrador que falta correr lotes_compra.sql."""
    negocio = negocio_activo_o_none()
    if not negocio or not funcion_activa(negocio, "lotes_compra"):
        return None
    activos()
    previo = _estado.get(negocio)
    return previo[1] if previo else None


def con_estado(config: dict, negocio_id: str) -> dict:
    """Agrega a la configuración del negocio «lotes_compra_instalado» (solo si el negocio usa compras por fecha).
    Si no se puede saber, la configuración queda como estaba: esto nunca debe romper el inicio de sesión."""
    try:
        with usando_negocio(negocio_id):
            listo = instalado()
        if listo is not None and "funciones" in config:
            config["funciones"]["lotes_compra_instalado"] = listo
    except Exception:
        pass
    return config


def olvidar_estado() -> None:
    """Para las pruebas: vuelve a revisar si el SQL está instalado."""
    _estado.clear()


def _marcar_no_disponible() -> None:
    negocio = negocio_activo_o_none()
    if negocio:
        _estado[negocio] = (time.monotonic(), False)


# ── Lo que hay en cada nivel, en el orden en que se vende ──────────────
def _consultar(nivel_ids, solo_con_saldo: bool = True) -> list:
    ids = sorted({int(i) for i in nivel_ids if i is not None})
    if not ids:
        return []
    return supabase.rpc("lotes_con_saldo", {"p_filtro": {"nivel_ids": ids, "solo_con_saldo": solo_con_saldo}}).execute().data or []


def _capa(fila: dict) -> dict:
    return {
        "lote_id": fila["id"], "compra_id": fila.get("compra_id"), "fecha": fila.get("fecha"),
        "precio_compra": float(fila["precio_compra"]), "cantidad": fila.get("cantidad"),
        "disponible": int(fila.get("disponible") or 0), "es_base": False,
    }


def capas_por_nivel(niveles: dict) -> dict:
    """{nivel_id: {"stock": n, "precio_compra": base}}  →  {nivel_id: [capa, ...]} con lo más antiguo primero.

    Una «capa» es un grupo de unidades con el mismo precio de compra: «Stock anterior» (la parte del stock que no
    viene de ninguna compra registrada, a precio de compra del producto) y una por cada compra que aún tiene unidades.
    La suma de lo disponible de todas las capas es siempre el stock del nivel."""
    por_nivel = {}
    for fila in _consultar(niveles.keys()):
        por_nivel.setdefault(fila["nivel_id"], []).append(fila)
    resultado = {}
    for nivel_id, info in niveles.items():
        lotes = [_capa(f) for f in por_nivel.get(nivel_id, []) if (f.get("disponible") or 0) > 0]
        stock = max(int(info.get("stock") or 0), 0)
        resto = stock - sum(c["disponible"] for c in lotes)
        capas = []
        if resto > 0:
            capas.append({"lote_id": LOTE_BASE, "compra_id": None, "fecha": None, "cantidad": None,
                          "precio_compra": float(info.get("precio_compra") or 0), "disponible": resto, "es_base": True})
        resultado[nivel_id] = capas + lotes
    return resultado


def adjuntar_a_productos(productos: list) -> list:
    """Al buscar productos para vender: cada nivel con compras registradas trae su lista `lotes` (de lo más antiguo a lo
    más nuevo; la primera es la que se vende por defecto). Los demás niveles no cambian."""
    niveles = {n["id"]: n for p in productos for n in (p.get("niveles") or [])}
    if not niveles or not activos():
        return productos
    try:
        capas = capas_por_nivel({i: {"stock": n.get("stock"), "precio_compra": n.get("precio_compra")} for i, n in niveles.items()})
    except APIError:
        _marcar_no_disponible()
        return productos
    for nivel_id, nivel in niveles.items():
        lista = capas.get(nivel_id) or []
        if any(not c["es_base"] for c in lista):
            nivel["lotes"] = lista
    return productos


# ── Vender: de qué compra sale cada línea ──────────────────────────────
def _repartir(total: float, cantidades: list) -> list:
    """Reparte un monto en Bs. entre varias partes, proporcional a sus cantidades y al centavo exacto."""
    centavos = round(float(total) * 100)
    suma = sum(cantidades)
    partes = [centavos * c // suma for c in cantidades]
    sobran = centavos - sum(partes)
    por_residuo = sorted(range(len(cantidades)), key=lambda i: (-(centavos * cantidades[i] % suma), i))
    for i in por_residuo[:sobran]:
        partes[i] += 1
    return [p / 100 for p in partes]


def _descripcion(capa: dict) -> str:
    if capa["es_base"]:
        return f"del {ETIQUETA_BASE.lower()} (Bs. {capa['precio_compra']:.2f})"
    return f"de la compra del {texto_fecha(capa['fecha'])} (Bs. {capa['precio_compra']:.2f})"


def asignar(lineas: list):
    """Decide de qué compra sale cada línea de una venta y con qué precio de compra queda anotada.

    Cada línea es un diccionario con nivel_id, cantidad, precio_unitario, subtotal y, si la persona eligió una compra,
    lote_id (LOTE_BASE = el stock anterior; vacío = lo más antiguo primero). Devuelve las filas definitivas: una línea
    que no cabe en una sola compra se parte en varias (cada una con su cantidad, su precio de compra y su parte exacta
    del subtotal). Cada fila trae `lote_id` (vacío para el stock anterior) y `precio_compra`.

    Si la compra elegida ya no tiene las unidades pedidas, lanza ErrorDeLote. Devuelve None si las compras por fecha
    dejaron de estar disponibles (la venta sigue como siempre)."""
    nivel_ids = {int(l["nivel_id"]) for l in lineas}
    try:
        info = {n["id"]: n for n in supabase.table("producto_niveles")
                .select("id, stock, precio_compra, nivel, productos(nombre)").in_("id", sorted(nivel_ids)).execute().data}
        faltan = nivel_ids - set(info)
        if faltan:
            raise ErrorDeLote("Uno de los productos del carrito ya no existe. Busca el producto otra vez.", status=400)
        capas = capas_por_nivel(info)
    except APIError:
        _marcar_no_disponible()
        return None

    def nombre(nivel_id):
        n = info[nivel_id]
        texto = (n.get("productos") or {}).get("nombre") or "producto"
        return f"{texto} ({n['nivel']})" if n.get("nivel") else texto

    partes = [None] * len(lineas)      # por línea: [(capa, cantidad), ...]

    # 1) Las líneas donde la persona eligió una compra: se reservan sus unidades primero
    for pos, linea in enumerate(lineas):
        elegido = linea.get("lote_id")
        cantidad = int(linea["cantidad"])
        if elegido is None or cantidad <= 0:
            continue
        nivel_id = int(linea["nivel_id"])
        capa = next((c for c in capas[nivel_id] if c["lote_id"] == elegido), None)
        if capa is None:
            raise ErrorDeLote(f"La compra que elegiste de «{nombre(nivel_id)}» ya no tiene unidades. "
                              f"Busca el producto otra vez para ver lo que queda.")
        if capa["disponible"] < cantidad:
            raise ErrorDeLote(f"De «{nombre(nivel_id)}» solo quedan {capa['disponible']} {_descripcion(capa)} "
                              f"y pediste {cantidad}. Baja la cantidad o elige otra compra.")
        capa["disponible"] -= cantidad
        partes[pos] = [(capa, cantidad)]

    # 2) Las demás: lo más antiguo primero
    for pos, linea in enumerate(lineas):
        if partes[pos] is not None:
            continue
        cantidad = int(linea["cantidad"])
        nivel_id = int(linea["nivel_id"])
        tomadas, faltan = [], cantidad
        for capa in capas[nivel_id]:
            if faltan <= 0:
                break
            toma = min(faltan, capa["disponible"])
            if toma > 0:
                capa["disponible"] -= toma
                tomadas.append((capa, toma))
                faltan -= toma
        if faltan > 0 or not tomadas:
            # No alcanza el stock (la base lo va a rechazar) o la cantidad no es válida: queda con el costo del producto
            base = {"lote_id": LOTE_BASE, "es_base": True, "precio_compra": float(info[nivel_id].get("precio_compra") or 0)}
            tomadas.append((base, max(faltan, 0) if tomadas else cantidad))
        partes[pos] = tomadas

    filas = []
    for linea, tomadas in zip(lineas, partes):
        cantidades = [c for _, c in tomadas]
        subtotales = [linea["subtotal"]] if len(tomadas) == 1 else _repartir(linea["subtotal"], cantidades)
        for (capa, cantidad), subtotal in zip(tomadas, subtotales):
            filas.append({**linea, "cantidad": cantidad, "subtotal": subtotal,
                          "precio_compra": capa["precio_compra"], "lote_id": capa["lote_id"] or None})
    return filas


# ── Comprar: guardar cada compra con su fecha y precio ─────────────────
def guardar_compra(compra_id, fecha, lineas: list, detalle_guardado: list):
    """Guarda un lote por cada línea de una compra ya registrada. Devuelve None si todo salió bien, o un aviso para
    mostrarle a la persona (la compra en sí ya está guardada y el stock ya subió)."""
    filas = []
    for pos, linea in enumerate(lineas):
        cantidad, precio = linea.get("cantidad"), linea.get("precio_unitario")
        if not isinstance(cantidad, (int, float)) or cantidad < 1 or not isinstance(precio, (int, float)) or precio < 0:
            continue
        guardado = detalle_guardado[pos] if pos < len(detalle_guardado) else {}
        fila = {"compra_id": compra_id, "producto_id": linea.get("producto_id"), "nivel_id": linea["nivel_id"],
                "precio_compra": round(float(precio), 2), "cantidad": int(cantidad)}
        if guardado.get("id") is not None and guardado.get("nivel_id") == linea["nivel_id"]:
            fila["detalle_compra_id"] = guardado["id"]
        if fecha:
            fila["fecha"] = fecha
        filas.append(fila)
    if not filas:
        return None
    try:
        supabase.table("compra_lotes").insert(filas).execute()
    except APIError as e:
        print(f"⚠️ No se pudo guardar la compra por fecha: {e.message}")
        if e.code in ("PGRST205", "PGRST202", "42P01", "42703"):
            _marcar_no_disponible()
        return ("La compra se registró y el stock subió, pero no se pudo guardar el precio de compra por fecha. "
                "Avísale a quien administra el sistema.")
    return None


def historial_de_nivel(nivel_id: int, limite: int = 8) -> list:
    """Las últimas compras de un nivel (de la más nueva a la más antigua), con cuántas unidades quedan de cada una."""
    try:
        filas = _consultar([nivel_id], solo_con_saldo=False)
    except APIError:
        _marcar_no_disponible()
        return []
    filas.sort(key=lambda f: (f.get("fecha") or "", f["id"]), reverse=True)
    filas = filas[:max(int(limite), 1)]
    compra_ids = sorted({f["compra_id"] for f in filas if f.get("compra_id")})
    compras = {}
    if compra_ids:
        try:
            for c in supabase.table("compras").select("id, numero_compra, proveedores(nombre)").in_("id", compra_ids).execute().data:
                compras[c["id"]] = c
        except APIError:
            pass
    resultado = []
    for f in filas:
        c = compras.get(f.get("compra_id")) or {}
        resultado.append({
            "lote_id": f["id"], "fecha": f.get("fecha"), "precio_compra": float(f["precio_compra"]),
            "cantidad": f["cantidad"], "disponible": f.get("disponible") or 0,
            "numero_compra": c.get("numero_compra"), "proveedor": (c.get("proveedores") or {}).get("nombre"),
        })
    return resultado


def fechas_de_lotes(lote_ids) -> dict:
    """{lote_id: fecha de la compra} (para los reportes). Si no hay compras por fecha, queda vacío."""
    ids = sorted({i for i in lote_ids if i})
    fechas = {}
    for i in range(0, len(ids), 150):
        try:
            for f in supabase.table("compra_lotes").select("id, fecha").in_("id", ids[i:i + 150]).execute().data or []:
                fechas[f["id"]] = f["fecha"]
        except APIError:
            break
    return fechas


def unir_lineas(filas: list) -> list:
    """Para las notas de venta que lee el cliente: las líneas del mismo producto y precio que se partieron por compra
    (cada una con su propio precio de compra) se vuelven a mostrar como una sola. Solo en los negocios con compras por fecha."""
    negocio = negocio_activo_o_none()
    if not negocio or not funcion_activa(negocio, "lotes_compra"):
        return filas
    posicion, resultado = {}, []
    for d in filas:
        clave = (d.get("producto_id"), d.get("nivel_id"), d.get("precio_unitario"),
                 d.get("promocion_id"), d.get("promocion_nombre"), bool(d.get("es_regalo")))
        if clave in posicion:
            base = resultado[posicion[clave]]
            base["cantidad"] += d["cantidad"]
            base["subtotal"] = round(float(base["subtotal"]) + float(d["subtotal"]), 2)
            base["descuento_promo"] = round(float(base.get("descuento_promo") or 0) + float(d.get("descuento_promo") or 0), 2)
        else:
            posicion[clave] = len(resultado)
            resultado.append({**d})
    return resultado
