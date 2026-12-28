from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from postgrest.exceptions import APIError
from app.supabase_client import supabase
from app.negocios import textos_pdf, funcion_activa, negocio_activo
from datetime import datetime, date
from app.core.fechas import desde_utc, hasta_utc, dia_bolivia
from app.core import consultas
from app.core import clientes_venta
from app import lotes
import io

router = APIRouter(prefix="/reportes", tags=["Reportes"])


def get_ventas_en_rango(inicio: str, fin: str):
    return supabase.table("ventas")\
        .select("*, clientes(nombre)")\
        .gte("fecha", desde_utc(inicio))\
        .lte("fecha", hasta_utc(fin))\
        .eq("estado", "completada")\
        .execute()


def get_compras_en_rango(inicio: str, fin: str):
    return supabase.table("compras")\
        .select("*, proveedores(nombre)")\
        .gte("fecha", desde_utc(inicio))\
        .lte("fecha", hasta_utc(fin))\
        .order("fecha", desc=True)\
        .execute()


def _monto_cobrado_ahora(v):
    total = v["total"]
    if v.get("es_credito"):
        return min(v.get("monto_recibido") or 0, total)
    return total


@router.get("/ventas/resumen")
def resumen_ventas(inicio: str, fin: str):
    result = get_ventas_en_rango(inicio, fin)
    ventas = result.data

    ingresos = sum(v["total"] for v in ventas)
    descuentos = sum(v.get("descuento") or 0 for v in ventas)
    cantidad = len(ventas)

    return {
        "total_transacciones": cantidad,
        "ingresos_totales": ingresos,
        "descuentos": descuentos,
        "ticket_promedio": ingresos / cantidad if cantidad > 0 else 0,
        "efectivo": sum(_monto_cobrado_ahora(v) for v in ventas if v.get("metodo_pago") == "efectivo"),
        "qr": sum(_monto_cobrado_ahora(v) for v in ventas if v.get("metodo_pago") in ["qr", "transferencia"]),
        "tarjeta": sum(_monto_cobrado_ahora(v) for v in ventas if v.get("metodo_pago") == "tarjeta"),
    }


@router.get("/ventas/lista")
def lista_ventas(inicio: str, fin: str):
    result = supabase.table("ventas")\
        .select("*, clientes(nombre)")\
        .gte("fecha", desde_utc(inicio))\
        .lte("fecha", hasta_utc(fin))\
        .order("fecha", desc=True)\
        .execute()

    ventas = [{**v} for v in result.data]
    # Nombre de la persona: el cliente registrado o, si la venta salió de un pedido, el nombre que escribió el vendedor
    clientes_venta.poner_nombres(ventas)
    # Cuánto costó lo que se vendió (precio de compra de cada producto vendido, no el del producto de hoy)
    costos = _costo_por_venta([v["id"] for v in ventas])
    for v in ventas:
        v["costo_total"] = costos.get(v["id"], 0)
    return ventas


def _costo_por_venta(venta_ids) -> dict:
    """{venta_id: suma de precio de compra × cantidad de sus líneas}"""
    if not venta_ids:
        return {}
    costos = {}
    for d in consultas.detalles_de_ventas(venta_ids, "venta_id, cantidad, precio_compra"):
        costos[d["venta_id"]] = costos.get(d["venta_id"], 0) + (d.get("precio_compra") or 0) * (d.get("cantidad") or 0)
    return {k: round(v, 2) for k, v in costos.items()}


@router.get("/ventas/top-productos")
def top_productos(inicio: str, fin: str):
    ventas = get_ventas_en_rango(inicio, fin)
    if not ventas.data:
        return []

    venta_ids = [v["id"] for v in ventas.data]
    detalles = supabase.table("detalle_ventas")\
        .select("*, productos(codigo, nombre)")\
        .in_("venta_id", venta_ids)\
        .execute()

    agrupado = {}
    for d in detalles.data:
        prod = d.get("productos") or {}
        pid = d["producto_id"]
        if pid not in agrupado:
            agrupado[pid] = {
                "codigo": prod.get("codigo", "—"),
                "nombre": prod.get("nombre", "Desconocido"),
                "unidades": 0,
                "ingresos": 0,
                "costo": 0,
                "ganancia": 0
            }
        agrupado[pid]["unidades"] += d["cantidad"]
        agrupado[pid]["ingresos"] += d["subtotal"]
        # Cada línea trae el precio de la compra de la que salió (puede haber varias compras del mismo producto)
        costo = (d.get("precio_compra") or 0) * d["cantidad"]
        agrupado[pid]["costo"] += costo
        agrupado[pid]["ganancia"] += d["subtotal"] - costo

    resultado = sorted(agrupado.values(), key=lambda x: x["unidades"], reverse=True)
    for fila in resultado:
        fila["costo"] = round(fila["costo"], 2)
        fila["ganancia"] = round(fila["ganancia"], 2)
    return resultado[:20]


@router.get("/stock-critico")
def stock_critico():
    result = supabase.table("producto_niveles")\
        .select("nivel, stock, stock_minimo, productos(codigo, nombre, categorias(nombre))")\
        .eq("activo", True)\
        .execute()

    criticos = []
    for n in result.data:
        if n["stock_minimo"] > 0 and n["stock"] <= n["stock_minimo"]:
            prod = n.get("productos") or {}
            criticos.append({
                "codigo": prod.get("codigo", "—"),
                "nombre": prod.get("nombre", "Desconocido"),
                "nivel": n["nivel"],
                "categoria": (prod.get("categorias") or {}).get("nombre", "—"),
                "stock": n["stock"],
                "minimo": n["stock_minimo"],
                "faltante": n["stock_minimo"] - n["stock"]
            })
    return sorted(criticos, key=lambda x: x["stock"])


@router.get("/rentabilidad")
def rentabilidad(inicio: str, fin: str):
    ventas = get_ventas_en_rango(inicio, fin)
    if not ventas.data:
        return {"ganancia_neta": 0}

    venta_ids = [v["id"] for v in ventas.data]
    detalles = supabase.table("detalle_ventas")\
        .select("subtotal, precio_compra, cantidad")\
        .in_("venta_id", venta_ids)\
        .execute()

    ganancia = sum(
        d["subtotal"] - ((d.get("precio_compra") or 0) * d["cantidad"])
        for d in detalles.data
    )
    # El descuento que se escribe a mano en la caja no está en las líneas de cada producto: se resta aparte,
    # porque ese dinero no entró (si no, la utilidad saldría más alta de lo real).
    descuentos = sum(v.get("descuento") or 0 for v in ventas.data)
    return {"ganancia_neta": round(ganancia - descuentos, 2) if descuentos else ganancia}


@router.get("/promociones")
def reporte_promociones(inicio: str, fin: str):
    """Cuánto se vendió con promociones, cuánto se regaló y cuánto costó, por promoción."""
    if not funcion_activa(negocio_activo(), "promociones"):
        raise HTTPException(status_code=403, detail="Las promociones no están activas en este negocio")

    vacio = {"instalado": True, "resumen": {
        "ventas_totales": 0, "ventas_con_promo": 0, "ahorro_clientes": 0, "descuentos": 0, "regalos_valor": 0,
        "regalos_unidades": 0, "regalos_costo": 0, "vendido": 0, "ganancia": 0}, "promociones": []}
    ventas = consultas.ventas_completadas(inicio, fin, "id")
    if not ventas:
        return vacio
    try:
        lineas = consultas.detalles_de_ventas(
            [v["id"] for v in ventas],
            "venta_id, promocion_id, promocion_nombre, cantidad, precio_compra, subtotal, descuento_promo, es_regalo")
    except APIError as e:
        if e.code in ("42703", "PGRST204"):      # todavía no existen las columnas de promoción
            return {**vacio, "instalado": False}
        raise

    por_promo, ventas_con_promo = {}, set()
    for d in lineas:
        if not d.get("promocion_nombre"):
            continue
        clave = d["promocion_id"] if d.get("promocion_id") is not None else f"n:{d['promocion_nombre']}"
        p = por_promo.setdefault(clave, {
            "promocion_id": d.get("promocion_id"), "nombre": d["promocion_nombre"], "eliminada": d.get("promocion_id") is None,
            "_ventas": set(), "unidades": 0, "descuento": 0.0, "regalos_unidades": 0, "regalos_valor": 0.0,
            "regalos_costo": 0.0, "vendido": 0.0, "costo": 0.0})
        p["_ventas"].add(d["venta_id"])
        ventas_con_promo.add(d["venta_id"])
        costo = float(d.get("precio_compra") or 0) * d["cantidad"]
        p["costo"] += costo
        if d.get("es_regalo"):
            p["regalos_unidades"] += d["cantidad"]
            p["regalos_valor"] += float(d.get("descuento_promo") or 0)
            p["regalos_costo"] += costo
        else:
            p["unidades"] += d["cantidad"]
            p["descuento"] += float(d.get("descuento_promo") or 0)
            p["vendido"] += float(d.get("subtotal") or 0)

    promociones = []
    for p in por_promo.values():
        p["ventas"] = len(p.pop("_ventas"))
        p["ahorro_clientes"] = p["descuento"] + p["regalos_valor"]
        p["ganancia"] = p["vendido"] - p["costo"]      # lo vendido menos el costo de todo lo entregado (regalos incluidos)
        promociones.append({k: (round(v, 2) if isinstance(v, float) else v) for k, v in p.items()})
    promociones.sort(key=lambda p: (-p["ventas"], p["nombre"]))

    suma = lambda campo: round(sum(p[campo] for p in por_promo.values()), 2)
    return {
        "instalado": True,
        "resumen": {
            "ventas_totales": len(ventas), "ventas_con_promo": len(ventas_con_promo),
            "ahorro_clientes": round(suma("descuento") + suma("regalos_valor"), 2), "descuentos": suma("descuento"),
            "regalos_valor": suma("regalos_valor"), "regalos_unidades": sum(p["regalos_unidades"] for p in por_promo.values()),
            "regalos_costo": suma("regalos_costo"), "vendido": suma("vendido"), "ganancia": suma("ganancia"),
        },
        "promociones": promociones,
    }


@router.get("/compras/lista")
def lista_compras(inicio: str, fin: str):
    result = get_compras_en_rango(inicio, fin)
    compras = []
    for c in result.data:
        row = {**c}
        row["proveedor_nombre"] = (c.get("proveedores") or {}).get("nombre") or "Sin proveedor"
        row.pop("proveedores", None)
        compras.append(row)
    return compras


@router.get("/compras/resumen")
def resumen_compras(inicio: str, fin: str):
    result = get_compras_en_rango(inicio, fin)
    compras = result.data
    return {
        "total_compras": len(compras),
        "total_gastado": sum(c["total"] for c in compras)
    }


@router.get("/excel")
def exportar_excel(inicio: str, fin: str):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    ventas_result = get_ventas_en_rango(inicio, fin)
    ventas_data = ventas_result.data
    venta_ids = [v["id"] for v in ventas_data]

    detalles_ventas_data = []
    if venta_ids:
        detalles_ventas_data = supabase.table("detalle_ventas")\
            .select("*, ventas(numero_venta), productos(codigo, nombre), producto_niveles(nivel)")\
            .in_("venta_id", venta_ids).execute().data

    compras_result = get_compras_en_rango(inicio, fin)
    compras_data = compras_result.data
    compra_ids = [c["id"] for c in compras_data]

    detalles_compras_data = []
    if compra_ids:
        detalles_compras_data = supabase.table("detalle_compras")\
            .select("*, compras(numero_compra), productos(codigo, nombre), producto_niveles(nivel)")\
            .in_("compra_id", compra_ids).execute().data

    inventario_data = supabase.table("producto_niveles")\
        .select("*, productos(codigo, nombre, categorias(nombre))")\
        .eq("activo", True).execute().data

    top = top_productos(inicio, fin)

    abonos_data = supabase.table("cliente_movimientos")\
        .select("*, clientes(nombre)")\
        .eq("tipo", "abono")\
        .gte("fecha", desde_utc(inicio))\
        .lte("fecha", hasta_utc(fin))\
        .order("fecha", desc=True)\
        .execute().data

    saldos_pendientes_data = supabase.table("clientes")\
        .select("*")\
        .gt("saldo_pendiente", 0)\
        .eq("activo", True)\
        .order("saldo_pendiente", desc=True)\
        .execute().data

    wb = Workbook()
    encabezado_fill = PatternFill(start_color=textos_pdf()["excel_principal"], end_color=textos_pdf()["excel_principal"], fill_type="solid")
    encabezado_font = Font(bold=True, color="FFFFFF")

    def escribir_encabezados(ws, encabezados):
        ws.append(encabezados)
        for cell in ws[1]:
            cell.fill = encabezado_fill
            cell.font = encabezado_font

    def autoajustar(ws):
        for col in ws.columns:
            largo = max((len(str(c.value)) for c in col if c.value is not None), default=10)
            ws.column_dimensions[col[0].column_letter].width = min(largo + 3, 40)

    # Hoja 1: Ventas
    ws1 = wb.active
    assert ws1 is not None
    ws1.title = "Ventas"
    escribir_encabezados(ws1, ["N° Venta", "Fecha", "Cliente", "Crédito", "Método", "Subtotal", "Descuento", "Total", "Costo compra", "Estado"])
    clientes_venta.poner_nombres(ventas_data)
    costo_de_venta = {}
    for d in detalles_ventas_data:
        costo_de_venta[d["venta_id"]] = costo_de_venta.get(d["venta_id"], 0) + (d.get("precio_compra") or 0) * (d.get("cantidad") or 0)
    for v in ventas_data:
        metodo_mostrar = "Crédito" if v.get("es_credito") else v.get("metodo_pago")
        ws1.append([
            v["numero_venta"], dia_bolivia(v["fecha"]) or "", v.get("cliente_nombre") or clientes_venta.SIN_CLIENTE,
            "Sí" if v.get("es_credito") else "No",
            metodo_mostrar, v.get("subtotal"), v.get("descuento"), v["total"],
            round(costo_de_venta.get(v["id"], 0), 2), v.get("estado")
        ])
    autoajustar(ws1)

    # Hoja 2: Detalle de ventas
    ws2 = wb.create_sheet("Detalle Ventas")
    con_promos = funcion_activa(negocio_activo(), "promociones")
    con_lotes = any(d.get("lote_id") for d in detalles_ventas_data)
    fechas_lote = lotes.fechas_de_lotes(d.get("lote_id") for d in detalles_ventas_data) if con_lotes else {}
    escribir_encabezados(ws2, ["N° Venta", "Producto", "Nivel", "Cantidad", "Precio Unitario", "Precio Compra", "Subtotal", "Costo Total", "Ganancia"]
                         + (["Fecha de la compra"] if con_lotes else [])
                         + (["Promoción", "Ahorro promo", "Regalo"] if con_promos else []))
    for d in detalles_ventas_data:
        venta_info = d.get("ventas") or {}
        prod = d.get("productos") or {}
        nivel = d.get("producto_niveles") or {}
        costo = round((d.get("precio_compra") or 0) * d["cantidad"], 2)
        ws2.append([
            venta_info.get("numero_venta"), prod.get("nombre"), nivel.get("nivel"),
            d["cantidad"], d["precio_unitario"], d.get("precio_compra") or 0, d["subtotal"],
            costo, round(d["subtotal"] - costo, 2)
        ] + ([dia_bolivia(fechas_lote.get(d.get("lote_id"))) or ""] if con_lotes else [])
          + ([d.get("promocion_nombre") or "", d.get("descuento_promo") or 0, "Sí" if d.get("es_regalo") else ""]
             if con_promos else []))
    autoajustar(ws2)

    # Hoja 3: Top productos
    ws3 = wb.create_sheet("Top Productos")
    escribir_encabezados(ws3, ["Código", "Producto", "Unidades", "Ingresos", "Costo Compra", "Ganancia"])
    for p in top:
        ws3.append([p["codigo"], p["nombre"], p["unidades"], p["ingresos"], p["costo"], p["ganancia"]])
    autoajustar(ws3)

    # Hoja 4: Inventario actual (todos los niveles)
    ws4 = wb.create_sheet("Inventario")
    escribir_encabezados(ws4, ["Código", "Producto", "Categoría", "Nivel", "Precio Compra", "Precio Venta", "Stock", "Stock Mínimo"])
    for n in inventario_data:
        prod = n.get("productos") or {}
        cat = (prod.get("categorias") or {}).get("nombre", "—")
        ws4.append([
            prod.get("codigo"), prod.get("nombre"), cat, n["nivel"],
            n["precio_compra"], n["precio_venta"], n["stock"], n["stock_minimo"]
        ])
    autoajustar(ws4)

    # Hoja 5: Compras a proveedores
    ws5 = wb.create_sheet("Compras")
    escribir_encabezados(ws5, ["N° Compra", "Proveedor", "Fecha", "Total", "Notas"])
    for c in compras_data:
        proveedor_nombre = (c.get("proveedores") or {}).get("nombre") or "Sin proveedor"
        ws5.append([c["numero_compra"], proveedor_nombre, dia_bolivia(c["fecha"]) or "", c["total"], c.get("notas", "")])
    autoajustar(ws5)

    # Hoja 6: Detalle de compras
    ws6 = wb.create_sheet("Detalle Compras")
    escribir_encabezados(ws6, ["N° Compra", "Producto", "Nivel", "Cantidad", "Precio Unitario", "Subtotal"])
    for d in detalles_compras_data:
        compra_info = d.get("compras") or {}
        prod = d.get("productos") or {}
        nivel = d.get("producto_niveles") or {}
        ws6.append([
            compra_info.get("numero_compra"), prod.get("nombre"), nivel.get("nivel"),
            d["cantidad"], d["precio_unitario"], d["subtotal"]
        ])
    autoajustar(ws6)

    # Hoja 7: Abonos de clientes (pagos a cuenta durante el período)
    ws7 = wb.create_sheet("Abonos de Clientes")
    escribir_encabezados(ws7, ["Cliente", "Fecha", "Monto", "Motivo"])
    for a in abonos_data:
        cliente_nombre = (a.get("clientes") or {}).get("nombre") or "—"
        ws7.append([cliente_nombre, dia_bolivia(a["fecha"]) or "", a["monto"], a.get("motivo", "")])
    autoajustar(ws7)

    # Hoja 8: Saldos pendientes actuales (foto del momento, no filtrado por fecha)
    ws8 = wb.create_sheet("Cuentas por Cobrar")
    escribir_encabezados(ws8, ["Cliente", "Teléfono", "Límite de Crédito", "Saldo Pendiente"])
    for c in saldos_pendientes_data:
        ws8.append([c["nombre"], c.get("telefono", ""), c["limite_credito"], c["saldo_pendiente"]])
    autoajustar(ws8)

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)

    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=Reporte_{inicio}_a_{fin}.xlsx"}
    )