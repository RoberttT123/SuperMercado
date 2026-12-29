"""
Pedidos de los vendedores, vistos desde la caja (admin y cajero).

El vendedor toma los pedidos en visita (módulo «pedidos», que sigue exactamente igual). Aquí la caja los
MIRA para saber qué productos se van a necesitar: no entrega, no cancela y no cambia nada. Por eso solo
hay lecturas, y el permiso es un módulo aparte («pedidos_vendedores» en app/negocios.py): darle este
módulo a la caja NO le da permiso para entregar, editar ni cancelar pedidos.

No necesita SQL nuevo: usa las mismas tablas de siempre (pedidos, detalle_pedidos, productos, producto_niveles).
"""
from typing import Optional

from fastapi import APIRouter, HTTPException

from app.core import consultas
from app.routers import pedidos as pedidos_del_vendedor
from app.supabase_client import supabase

router = APIRouter(prefix="/pedidos-vendedores", tags=["Pedidos de vendedores"])

ESTADOS = ("pendiente", "entregado", "cancelado")
LIMITE_HISTORIAL = 100   # igual que el historial del vendedor

CAMPOS_PEDIDO = "*, clientes(nombre)"
CAMPOS_HISTORIAL = "*, ventas(numero_venta, total, fecha, metodo_pago), clientes(nombre)"
CAMPOS_LINEA = "*, productos(nombre, codigo), producto_niveles(nivel, stock, stock_minimo)"


def _con_lineas(pedidos: list) -> list:
    """Cada pedido con sus productos (y el stock de hoy de cada uno) y su total."""
    lineas = consultas.detalles_de_pedidos([p["id"] for p in pedidos], CAMPOS_LINEA)
    por_pedido = {}
    for d in lineas:
        por_pedido.setdefault(d["pedido_id"], []).append(d)

    resultado = []
    for p in pedidos:
        items = []
        for d in sorted(por_pedido.get(p["id"], []), key=lambda x: x["id"]):
            producto = d.get("productos") or {}
            nivel = d.get("producto_niveles") or {}
            cantidad = d.get("cantidad") or 0
            precio = float(d.get("precio_venta") or 0)
            items.append({
                "producto_id": d.get("producto_id"),
                "nivel_id": d.get("nivel_id"),
                "producto": producto.get("nombre") or "—",
                "codigo": producto.get("codigo"),
                "nivel": nivel.get("nivel") or "",
                "cantidad": cantidad,
                "precio_venta": precio,
                "subtotal": round(cantidad * precio, 2),
                "stock": nivel.get("stock"),
                "stock_minimo": nivel.get("stock_minimo"),
            })
        resultado.append({
            "id": p["id"],
            "numero": p.get("numero"),
            "cliente": p.get("cliente"),
            "cliente_registrado": (p.get("clientes") or {}).get("nombre"),
            "vendedor": p.get("vendedor"),
            "notas": p.get("notas"),
            "estado": p.get("estado"),
            "fecha": p.get("fecha"),
            "venta": p.get("ventas"),
            "items": items,
            "total": round(sum(i["subtotal"] for i in items), 2),
        })
    return resultado


def _estado_del_producto(cantidad, stock, stock_minimo):
    """(falta, queda, estado) de un producto: lo pedido contra el stock de hoy.

    · falta  → no alcanza el stock para todos los pedidos (estado «falta»)
    · justo  → alcanza, pero después de entregar todo quedaría en el mínimo o por debajo (como el «stock crítico»)
    · ok     → alcanza y sobra
    """
    if stock is None:
        return None, None, "sin_dato"
    falta = max(0, cantidad - stock)
    queda = stock - cantidad
    if falta > 0:
        return falta, queda, "falta"
    if (stock_minimo or 0) > 0 and queda <= stock_minimo:
        return 0, queda, "justo"
    return 0, queda, "ok"


def _resumen_de_productos(pedidos: list) -> list:
    """Suma lo que piden TODOS los pedidos por producto y presentación (nivel) y lo compara con el stock de hoy.
    Primero salen los que no alcanzan, después los que quedarían justos y al final los que sobran."""
    filas = {}
    for p in pedidos:
        for it in p["items"]:
            clave = it["nivel_id"] if it["nivel_id"] is not None else f"producto-{it['producto_id']}"
            f = filas.get(clave)
            if f is None:
                f = filas[clave] = {
                    "producto_id": it["producto_id"], "nivel_id": it["nivel_id"],
                    "producto": it["producto"], "codigo": it["codigo"], "nivel": it["nivel"],
                    "cantidad": 0, "stock": it["stock"], "stock_minimo": it["stock_minimo"],
                    "detalle": [],
                }
            f["cantidad"] += it["cantidad"]
            f["detalle"].append({
                "pedido_id": p["id"], "numero": p["numero"], "cliente": p["cliente"],
                "vendedor": p["vendedor"], "cantidad": it["cantidad"],
            })

    resultado = list(filas.values())
    for f in resultado:
        f["falta"], f["queda"], f["estado"] = _estado_del_producto(f["cantidad"], f["stock"], f["stock_minimo"])
        f["pedidos"] = len({d["pedido_id"] for d in f["detalle"]})

    orden = {"falta": 0, "justo": 1, "sin_dato": 2, "ok": 3}
    resultado.sort(key=lambda f: (orden[f["estado"]], -(f["falta"] or 0), f["producto"].lower(), f["nivel"]))
    return resultado


@router.get("/conteo")
def conteo():
    """Cuántos pedidos están esperando (el numerito rojo del menú)."""
    return {"pendientes": len(consultas.pedidos_pendientes("id"))}


@router.get("/pendientes")
def pendientes(vendedor: Optional[str] = None):
    """Los pedidos que esperan entrega, con sus productos, y la suma de lo que se va a necesitar.
    Con ?vendedor=… solo los de ese vendedor (la lista de vendedores siempre trae a todos)."""
    todos = consultas.pedidos_pendientes(CAMPOS_PEDIDO)

    cuenta = {}
    for p in todos:
        cuenta[p.get("vendedor")] = cuenta.get(p.get("vendedor"), 0) + 1
    vendedores = [{"vendedor": v, "pedidos": n}
                  for v, n in sorted(cuenta.items(), key=lambda x: (x[0] is None, (x[0] or "").lower()))]

    elegidos = [p for p in todos if p.get("vendedor") == vendedor] if vendedor else todos
    elegidos.sort(key=lambda p: (p.get("fecha") or "", p["id"]), reverse=True)   # los más nuevos primero

    pedidos = _con_lineas(elegidos)
    productos = _resumen_de_productos(pedidos)
    return {
        "resumen": {
            "pedidos": len(pedidos),
            "pedidos_en_total": len(todos),
            "productos": len(productos),
            "con_falta": sum(1 for f in productos if f["estado"] == "falta"),
            "total": round(sum(p["total"] for p in pedidos), 2),
        },
        "vendedores": vendedores,
        "productos": productos,
        "pedidos": pedidos,
    }


@router.get("/historial")
def historial(estado: str = "todos", vendedor: Optional[str] = None):
    """Los últimos pedidos de todos los vendedores (entregados, cancelados o pendientes), con sus productos."""
    if estado != "todos" and estado not in ESTADOS:
        raise HTTPException(status_code=400, detail="Estado no válido")
    consulta = supabase.table("pedidos").select(CAMPOS_HISTORIAL).order("fecha", desc=True).limit(LIMITE_HISTORIAL)
    if estado != "todos":
        consulta = consulta.eq("estado", estado)
    if vendedor:
        consulta = consulta.eq("vendedor", vendedor)
    return {"pedidos": _con_lineas(consulta.execute().data or []), "limite": LIMITE_HISTORIAL}


@router.get("/{pedido_id}/pdf")
def hoja_del_pedido(pedido_id: int):
    """La misma hoja de pedido que descarga el vendedor, para que la caja pueda imprimirla y preparar el pedido."""
    return pedidos_del_vendedor.descargar_pdf_pedido(pedido_id)
