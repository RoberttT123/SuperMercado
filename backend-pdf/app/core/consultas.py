"""
Consultas completas para los reportes.

Supabase devuelve como máximo 1000 filas por consulta y rechaza direcciones muy largas, así que
una consulta común se queda corta cuando hay muchas ventas. Estas funciones piden de a trozos
(ids en grupos y filas por páginas) hasta traer todo.
"""
from app.core.fechas import desde_utc, hasta_utc
from app.supabase_client import supabase

PAGINA = 1000        # filas por consulta (el máximo que entrega Supabase)
TROZO_DE_IDS = 150   # ids por consulta (con más, la dirección se vuelve demasiado larga)


def _paginar(armar_consulta) -> list:
    """Repite la consulta (ordenada por id) pidiendo página tras página hasta que no queden filas."""
    filas, desde = [], 0
    while True:
        lote = armar_consulta().order("id").range(desde, desde + PAGINA - 1).execute().data or []
        filas.extend(lote)
        if len(lote) < PAGINA:
            return filas
        desde += PAGINA


def ventas_completadas(inicio: str, fin: str, campos: str = "id, fecha, total, descuento") -> list:
    """Todas las ventas completadas del rango (fechas 'AAAA-MM-DD', hora de Bolivia)."""
    return _paginar(lambda: supabase.table("ventas").select(campos)
                    .gte("fecha", desde_utc(inicio)).lte("fecha", hasta_utc(fin))
                    .eq("estado", "completada"))


def detalles_de_ventas(venta_ids, campos: str) -> list:
    """Todas las líneas de esas ventas."""
    ids = list(venta_ids)
    filas = []
    for i in range(0, len(ids), TROZO_DE_IDS):
        trozo = ids[i:i + TROZO_DE_IDS]
        filas.extend(_paginar(lambda: supabase.table("detalle_ventas").select(campos).in_("venta_id", trozo)))
    return filas


def pedidos_pendientes(campos: str) -> list:
    """Todos los pedidos que los vendedores tomaron y todavía no se entregan ni se cancelaron."""
    return _paginar(lambda: supabase.table("pedidos").select(campos).eq("estado", "pendiente"))


def detalles_de_pedidos(pedido_ids, campos: str) -> list:
    """Todas las líneas de esos pedidos."""
    ids = list(pedido_ids)
    filas = []
    for i in range(0, len(ids), TROZO_DE_IDS):
        trozo = ids[i:i + TROZO_DE_IDS]
        filas.extend(_paginar(lambda: supabase.table("detalle_pedidos").select(campos).in_("pedido_id", trozo)))
    return filas
