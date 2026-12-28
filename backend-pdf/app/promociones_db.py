"""
Promociones: lo que se lee y se guarda en la base de datos del negocio, y el cálculo del carrito.

El cálculo en sí está en app/promociones_motor.py (sin base de datos). Aquí se junta lo que
ese cálculo necesita (promociones vigentes, precio, costo y stock de cada producto) y se
valida lo que llega del navegador. Lo usan:
  · POST /promociones/calcular  →  el POS, para mostrar el total con las promociones
  · POST /ventas/                →  el cobro: el servidor VUELVE a calcular todo; no le cree
                                    al navegador ni los precios, ni los costos, ni los regalos.

Si todavía no se ejecutó sql/promociones.sql en la base del negocio, las promociones
simplemente no existen: se vende normal, sin errores.
"""
from collections import defaultdict
from typing import Optional

from fastapi import HTTPException
from postgrest.exceptions import APIError

from app.core.fechas import ahora_bolivia
from app.supabase_client import supabase
from app import promociones_motor as motor

_TABLA_NO_EXISTE = {"PGRST205", "42P01"}   # la tabla no existe en la base (falta ejecutar sql/promociones.sql)
CAMPOS_NIVEL = "id, producto_id, nivel, precio_venta, precio_compra, stock, activo, productos(nombre, codigo)"


def _tabla_no_existe(error: Exception) -> bool:
    return getattr(error, "code", None) in _TABLA_NO_EXISTE


# ── Lectura ───────────────────────────────────────────────────────────
def cargar_promociones(solo_activas: bool = False) -> tuple:
    """(instaladas, [promociones con sus items]). instaladas=False si falta ejecutar sql/promociones.sql."""
    try:
        consulta = supabase.table("promociones").select("*")
        if solo_activas:
            consulta = consulta.eq("activa", True)
        promos = consulta.order("id").execute().data or []
        items = []
        if promos:
            items = supabase.table("promocion_items").select("*")\
                .in_("promocion_id", [p["id"] for p in promos]).order("id").execute().data or []
    except APIError as e:
        if _tabla_no_existe(e):
            return False, []
        raise
    por_promo = defaultdict(list)
    for it in items:
        por_promo[it["promocion_id"]].append(it)
    for p in promos:
        p["items"] = por_promo.get(p["id"], [])
    return True, promos


def cargar_niveles(ids) -> dict:
    """{nivel_id: datos} de los productos pedidos (precio, costo, stock y nombre), sin importar si están activos."""
    ids = sorted({int(i) for i in ids})
    if not ids:
        return {}
    filas = supabase.table("producto_niveles").select(CAMPOS_NIVEL).in_("id", ids).execute().data or []
    niveles = {}
    for f in filas:
        prod = f.get("productos") or {}
        niveles[int(f["id"])] = {
            "producto_id": f["producto_id"], "nivel": f.get("nivel"), "nombre": prod.get("nombre"),
            "codigo": prod.get("codigo"), "precio_venta": f.get("precio_venta") or 0,
            "precio_compra": f.get("precio_compra") or 0, "stock": f.get("stock") or 0,
            "activo": f.get("activo") is not False,
        }
    return niveles


def _niveles_de(promos, extra=()) -> set:
    ids = {int(n) for n in extra}
    for p in promos:
        ids.update(int(it["nivel_id"]) for it in p.get("items", []))
    return ids


# ── Para el admin ─────────────────────────────────────────────────────
def listar_para_admin(ahora=None) -> dict:
    """Todas las promociones, con su regla en palabras, su estado y avisos de configuración."""
    ahora = ahora or ahora_bolivia()
    instaladas, promos = cargar_promociones()
    if not instaladas:
        return {"instalado": False, "promociones": []}
    niveles = cargar_niveles(_niveles_de(promos))
    salida = []
    for p in promos:
        lleva, regalo = motor.agrupar_items(p)
        salida.append({
            **{k: p.get(k) for k in ("id", "nombre", "descripcion", "tipo", "activa", "precio_combo", "descuento_modo",
                                      "descuento_valor", "fecha_inicio", "fecha_fin", "dias_semana", "hora_inicio",
                                      "hora_fin", "limite_por_venta", "prioridad")},
            "items": [_item_con_nombre(it, niveles) for it in p["items"]],
            "regla": motor.texto_regla(p, niveles),
            "vigencia": motor.texto_vigencia(p),
            "estado": motor.estado_promo(p, ahora),
            "alertas": motor.alertas_de_configuracion(p, niveles),
            "nota": motor.nota_de_costo(p, niveles),
        })
    return {"instalado": True, "promociones": salida}


def _item_con_nombre(it: dict, niveles: dict) -> dict:
    info = niveles.get(int(it["nivel_id"]), {})
    return {
        "rol": it["rol"], "nivel_id": int(it["nivel_id"]), "cantidad": int(it["cantidad"]),
        "producto_id": info.get("producto_id"), "nombre": info.get("nombre"), "nivel": info.get("nivel"),
        "codigo": info.get("codigo"), "precio_venta": info.get("precio_venta"),
        "precio_compra": info.get("precio_compra"), "stock": info.get("stock"),
    }


# ── Para el POS ───────────────────────────────────────────────────────
def vigentes_para_pos(ahora=None) -> dict:
    """Las promociones que valen en este momento, para mostrarlas en el POS."""
    ahora = ahora or ahora_bolivia()
    instaladas, promos = cargar_promociones(solo_activas=True)
    if not instaladas:
        return {"instalado": False, "promociones": []}
    promos = [p for p in promos if motor.esta_vigente(p, ahora)]
    niveles = cargar_niveles(_niveles_de(promos))
    salida = []
    for p in promos:
        lleva, regalo = motor.agrupar_items(p)
        if any(n not in niveles or not niveles[n]["activo"] for n in list(lleva) + list(regalo)):
            continue    # usa un producto eliminado: no se muestra ni se aplica
        salida.append({
            "id": p["id"], "nombre": p["nombre"], "descripcion": p.get("descripcion"), "tipo": p["tipo"],
            "regla": motor.texto_regla(p, niveles), "vigencia": motor.texto_vigencia(p),
            "items": [_item_con_nombre(it, niveles) for it in p["items"]],
        })
    return {"instalado": True, "promociones": salida}


class ErrorDeCarrito(Exception):
    """El carrito trae algo que no se puede vender (producto inexistente, cantidad 0...)."""

    def __init__(self, mensaje: str, status: int = 400):
        super().__init__(mensaje)
        self.mensaje, self.status = mensaje, status


def calcular_carrito(items, excluidas=(), ahora=None, con_promociones: bool = True) -> dict:
    """Calcula las líneas de venta y los totales de un carrito.

    items: [{"nivel_id", "cantidad", "precio_unitario" (opcional: solo si se cambió a mano)}]
    con_promociones=False: no aplica ninguna promoción (el negocio no las usa).
    Devuelve lo mismo que motor.calcular + "instalado" (si las promociones existen en la base),
    "niveles" (datos de cada producto) y "manuales" (niveles cuyo precio se cambió a mano).
    Lanza ErrorDeCarrito si hay algo inválido."""
    ahora = ahora or ahora_bolivia()
    if not items:
        raise ErrorDeCarrito("El carrito está vacío")
    for it in items:
        if int(it["cantidad"]) <= 0:
            raise ErrorDeCarrito("Las cantidades deben ser mayores a 0")
        if it.get("precio_unitario") is not None and float(it["precio_unitario"]) < 0:
            raise ErrorDeCarrito("Los precios no pueden ser negativos")

    instaladas, promos = (False, [])
    if con_promociones:
        instaladas, promos = cargar_promociones(solo_activas=True)
        promos = [p for p in promos if motor.esta_vigente(p, ahora)]

    niveles = cargar_niveles(_niveles_de(promos, extra=(i["nivel_id"] for i in items)))
    for it in items:
        n = int(it["nivel_id"])
        if n not in niveles:
            raise ErrorDeCarrito(f"Un producto del carrito ya no existe (nivel {n}). Quítalo y vuelve a agregarlo.")
        if not niveles[n]["activo"]:
            raise ErrorDeCarrito(f"«{niveles[n]['nombre']} ({niveles[n]['nivel']})» fue eliminado del inventario.")

    try:
        resultado = motor.calcular(items, promos, niveles, excluidas)
    except ValueError as e:
        raise ErrorDeCarrito(str(e))
    resultado["instalado"] = instaladas
    resultado["niveles"] = niveles
    resultado["manuales"] = sorted({
        int(i["nivel_id"]) for i in items
        if i.get("precio_unitario") is not None
        and motor.centavos(i["precio_unitario"]) != motor.centavos(niveles[int(i["nivel_id"])]["precio_venta"])
    })
    return resultado


def para_respuesta(resultado: dict) -> dict:
    """Lo que se le manda al POS (sin los datos internos de los productos)."""
    return {k: v for k, v in resultado.items() if k not in ("niveles", "manuales")}


# ── Guardar (solo admin) ──────────────────────────────────────────────
def guardar(promocion_id: Optional[int], datos: dict, items: list) -> int:
    """Crea (promocion_id=None) o reemplaza una promoción y sus productos, todo o nada (función SQL)."""
    try:
        r = supabase.rpc("guardar_promocion", {"p_id": promocion_id, "p_datos": datos, "p_items": items}).execute()
    except APIError as e:
        if _tabla_no_existe(e) or getattr(e, "code", None) in ("PGRST202", "42883"):
            raise HTTPException(status_code=409, detail="Las promociones todavía no están instaladas en la base de datos de este negocio (falta ejecutar sql/promociones.sql).")
        if getattr(e, "code", None) == "P0002":
            raise HTTPException(status_code=404, detail="La promoción ya no existe")
        if getattr(e, "code", None) in ("22023", "23514", "23503", "23505"):
            raise HTTPException(status_code=400, detail=f"No se pudo guardar la promoción: {e.message}")
        raise
    nuevo_id = r.data if isinstance(r.data, int) else (r.data[0] if isinstance(r.data, list) and r.data else None)
    if nuevo_id is None:
        raise HTTPException(status_code=500, detail="No se pudo guardar la promoción")
    return int(nuevo_id)
