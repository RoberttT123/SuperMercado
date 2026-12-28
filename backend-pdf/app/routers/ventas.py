from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from postgrest.exceptions import APIError
from app.supabase_client import supabase
from app.negocios import textos_pdf, funcion_activa, tiene_permiso, venta_con_precios_del_servidor, roles_de_modulo
from app.core import historial
from app.core import clientes_venta
from app.core.fechas import ahora_bolivia, texto_fecha
from app import lotes
from app import promociones_db as promos_db
from app import promociones_motor as motor
from pydantic import BaseModel
from typing import Optional, List
import unicodedata
import uuid
import io

router = APIRouter(prefix="/ventas", tags=["Ventas"])


class ItemVenta(BaseModel):
    producto_id: int
    nivel_id: int
    cantidad: int
    precio_unitario: float
    precio_compra: float
    subtotal: float
    # Solo lo usan los negocios donde el servidor pone los precios (ver app/negocios.py):
    # true cuando la persona cambió el precio de esta línea a mano.
    precio_manual: bool = False
    # Compras por fecha (solo si el negocio las usa): de qué compra sale esta línea.
    # Vacío = lo más antiguo primero; 0 = el «stock anterior»; otro número = esa compra.
    lote_id: Optional[int] = None


class VentaCreate(BaseModel):
    items: List[ItemVenta]
    metodo_pago: str = "efectivo"
    monto_recibido: Optional[float] = None
    descuento: float = 0
    notas: Optional[str] = None
    caja_id: Optional[int] = None
    cliente_id: Optional[int] = None
    es_credito: bool = False
    # Solo para negocios donde el servidor pone los precios:
    promos_excluidas: List[int] = []          # promociones que el cajero decidió no aplicar en esta venta
    total_esperado: Optional[float] = None    # el total que vio la persona; si cambió, no se cobra a ciegas
    ahorro_esperado: Optional[float] = None   # lo que vio que ahorraba el cliente (descuentos + regalos): si cambió, tampoco


# ── Rutas SIN parámetros dinámicos PRIMERO ──────────────────────────

@router.get("/")
def get_ventas(caja_id: Optional[int] = None, limit: int = 100):
    query = supabase.table("ventas")\
        .select("*")\
        .order("fecha", desc=True)\
        .limit(limit)
    if caja_id:
        query = query.eq("caja_id", caja_id)
    return query.execute().data


@router.post("/")
def crear_venta(venta: VentaCreate, request: Request):
    usuario = getattr(request.state, "usuario", None) or {}
    negocio = usuario.get("negocio")
    if negocio and venta_con_precios_del_servidor(negocio):
        return _crear_venta_del_servidor(venta, usuario)
    return _crear_venta_clasica(venta)


def _crear_venta_clasica(venta: VentaCreate):
    """La venta de siempre: los precios y costos los manda el navegador (la usa el supermercado)."""
    # Validaciones de crédito ANTES de crear nada
    if venta.es_credito:
        if not venta.cliente_id:
            raise HTTPException(status_code=400, detail="Debes seleccionar un cliente para vender a crédito")
        cliente = supabase.table("clientes").select("limite_credito").eq("id", venta.cliente_id).execute()
        if not cliente.data or (cliente.data[0]["limite_credito"] or 0) <= 0:
            raise HTTPException(status_code=400, detail="Este cliente no tiene línea de crédito habilitada")

    subtotal = sum(item.subtotal for item in venta.items)
    total = subtotal - venta.descuento

    # El "cambio" solo aplica a ventas normales en efectivo, no a ventas a crédito
    cambio = 0
    if venta.monto_recibido and not venta.es_credito:
        cambio = venta.monto_recibido - total

    numero = f"V-{ahora_bolivia().strftime('%Y%m%d')}-{str(uuid.uuid4())[:4].upper()}"

    # Compras por fecha: de qué compra sale cada línea y con qué precio de compra queda anotada.
    # Se decide ANTES de crear nada, así si la compra elegida ya no tiene unidades se avisa sin dejar nada a medias.
    con_lotes, filas = False, None
    if lotes.activos():
        try:
            filas = lotes.asignar([{
                "producto_id": i.producto_id, "nivel_id": i.nivel_id, "cantidad": i.cantidad,
                "precio_unitario": i.precio_unitario, "precio_compra": i.precio_compra,
                "subtotal": i.subtotal, "lote_id": i.lote_id} for i in venta.items])
        except lotes.ErrorDeLote as e:
            raise HTTPException(status_code=e.status, detail=str(e))
        con_lotes = filas is not None
    if filas is None:
        filas = [{"producto_id": i.producto_id, "nivel_id": i.nivel_id, "cantidad": i.cantidad,
                  "precio_unitario": i.precio_unitario, "precio_compra": i.precio_compra,
                  "subtotal": i.subtotal} for i in venta.items]

    # 1. Crear venta
    nueva_venta = supabase.table("ventas").insert({
        "numero_venta": numero,
        "caja_id": venta.caja_id,
        "subtotal": subtotal,
        "descuento": venta.descuento,
        "total": total,
        "metodo_pago": venta.metodo_pago,
        "monto_recibido": venta.monto_recibido,
        "cambio": cambio,
        "notas": venta.notas,
        "estado": "completada",
        "cliente_id": venta.cliente_id,
        "es_credito": venta.es_credito
    }).execute()

    if not nueva_venta.data:
        raise HTTPException(status_code=500, detail="Error al crear la venta")

    venta_id = nueva_venta.data[0]["id"]

    # 2. Insertar TODO el detalle en una sola llamada (batch). Con compras por fecha, una línea puede
    #    partirse en varias (una por compra) y todas llevan lote_id (una inserción en lote exige las mismas columnas).
    detalle_rows = []
    for f in filas:
        fila = {
            "venta_id": venta_id,
            "producto_id": f["producto_id"],
            "nivel_id": f["nivel_id"],
            "cantidad": f["cantidad"],
            "precio_unitario": f["precio_unitario"],
            "precio_compra": f["precio_compra"],
            "subtotal": f["subtotal"]
        }
        if con_lotes:
            fila["lote_id"] = f["lote_id"]
        detalle_rows.append(fila)

    # 3. Descontar stock del nivel exacto + registrar movimientos, en 1 sola llamada.
    #    Si algo falla (por ejemplo, no alcanza el stock) la venta no queda a medias: se borra.
    items_json = _agrupar_por_nivel(filas)
    try:
        supabase.table("detalle_ventas").insert(detalle_rows).execute()
        supabase.rpc("procesar_venta_niveles", {"p_items": items_json}).execute()
    except Exception as e:
        _deshacer_venta(venta_id)
        if isinstance(e, APIError):
            raise HTTPException(status_code=400, detail=f"No se pudo registrar la venta: {e.message}")
        raise

    # 4. Si es venta a crédito, cargar el saldo pendiente a la cuenta del cliente
    if venta.es_credito and venta.cliente_id:
        saldo_credito = max(0, total - (venta.monto_recibido or 0))
        if saldo_credito > 0:
            supabase.rpc("registrar_cargo_cliente", {
                "p_cliente_id": venta.cliente_id,
                "p_monto": saldo_credito,
                "p_motivo": f"Venta {numero}",
                "p_venta_id": venta_id
            }).execute()

    return {
        "success": True,
        "numero_venta": numero,
        "total": total,
        "cambio": cambio,
        "venta_id": venta_id
    }


def _deshacer_venta(venta_id: int) -> None:
    """Borra una venta que quedó a medias (por ejemplo, si no se pudo descontar el stock)."""
    for tabla, columna in (("detalle_ventas", "venta_id"), ("ventas", "id")):
        try:
            supabase.table(tabla).delete().eq(columna, venta_id).execute()
        except Exception as e:
            print(f"⚠️ No se pudo limpiar la venta {venta_id} ({tabla}): {e}")


def _crear_venta_del_servidor(venta: VentaCreate, usuario: dict):
    """Venta donde el SERVIDOR pone los precios, las promociones, los regalos y los costos.

    El navegador solo dice qué productos y cuántos, si cambió algún precio a mano y qué promociones
    quitó; todo lo demás se vuelve a calcular aquí con los datos reales de la base. Así ningún
    navegador (ni un cajero con malas intenciones) puede inventar precios, regalos o descuentos,
    y el costo de cada línea (para la utilidad) sale siempre de la base."""
    negocio, rol = usuario["negocio"], usuario.get("role")

    if not venta.items:
        raise HTTPException(status_code=400, detail="El carrito está vacío")

    # Descuento libre en Bs.: solo quien tiene permiso
    descuento_c = motor.centavos(venta.descuento or 0)
    if descuento_c < 0:
        raise HTTPException(status_code=400, detail="El descuento no puede ser negativo")
    if descuento_c > 0 and not tiene_permiso(negocio, rol, "descuento_manual"):
        raise HTTPException(status_code=403, detail="Solo el administrador puede dar un descuento a mano")

    # Validaciones de crédito ANTES de crear nada
    if venta.es_credito:
        if not venta.cliente_id:
            raise HTTPException(status_code=400, detail="Debes seleccionar un cliente para vender a crédito")
        cliente = supabase.table("clientes").select("limite_credito").eq("id", venta.cliente_id).execute()
        if not cliente.data or (cliente.data[0]["limite_credito"] or 0) <= 0:
            raise HTTPException(status_code=400, detail="Este cliente no tiene línea de crédito habilitada")

    # Precios, promociones y regalos: se calculan aquí. El precio que manda el navegador solo
    # cuenta si la persona lo cambió a mano (y tiene permiso para hacerlo).
    lineas_pedidas = [{
        "nivel_id": i.nivel_id, "cantidad": i.cantidad,
        "precio_unitario": i.precio_unitario if i.precio_manual else None,
    } for i in venta.items]
    try:
        calculo = promos_db.calcular_carrito(
            lineas_pedidas, venta.promos_excluidas, con_promociones=funcion_activa(negocio, "promociones"))
    except promos_db.ErrorDeCarrito as e:
        raise HTTPException(status_code=e.status, detail=e.mensaje)

    if calculo["manuales"] and not tiene_permiso(negocio, rol, "precio_manual"):
        raise HTTPException(status_code=403, detail="Solo el administrador puede cambiar el precio de un producto en la venta")

    subtotal_c = motor.centavos(calculo["subtotal"])
    if descuento_c > subtotal_c:
        raise HTTPException(status_code=400, detail="El descuento no puede ser mayor al total de la venta")
    total_c = subtotal_c - descuento_c
    subtotal, descuento, total = motor.a_bs(subtotal_c), motor.a_bs(descuento_c), motor.a_bs(total_c)

    # Si lo que se va a cobrar no es lo que la persona vio (cambió un precio, venció una promoción...), se avisa
    if venta.total_esperado is not None and abs(motor.centavos(venta.total_esperado) - total_c) > 0:
        raise HTTPException(
            status_code=409,
            detail=f"El total cambió: ahora es Bs. {total:.2f} y en pantalla se veía Bs. {venta.total_esperado:.2f} "
                   f"(cambió un precio o una promoción). Revisa el carrito y vuelve a cobrar.")
    # Un regalo no cambia el total pero sí lo que hay que entregar: si una promoción se pausó o se quedó
    # sin stock mientras se cobraba, la persona tiene que enterarse antes de prometer algo que no va a salir.
    ahorro_c = motor.centavos(calculo["ahorro_total"])
    if venta.ahorro_esperado is not None and abs(motor.centavos(venta.ahorro_esperado) - ahorro_c) > 0:
        raise HTTPException(
            status_code=409,
            detail=f"Las promociones cambiaron: ahora el cliente ahorra Bs. {motor.a_bs(ahorro_c):.2f} y en pantalla se veía "
                   f"Bs. {venta.ahorro_esperado:.2f} (una promoción se pausó, venció o se quedó sin stock). "
                   f"Revisa el carrito y vuelve a cobrar.")

    # Stock: se revisa ANTES de guardar nada (los regalos también descuentan stock)
    necesarias = {}
    for linea in calculo["lineas"]:
        necesarias[linea["nivel_id"]] = necesarias.get(linea["nivel_id"], 0) + linea["cantidad"]
    for nivel_id, cantidad in necesarias.items():
        info = calculo["niveles"][nivel_id]
        hay = info.get("stock") or 0
        if cantidad > hay:
            raise HTTPException(
                status_code=400,
                detail=f"No hay stock suficiente de «{info['nombre']} ({info['nivel']})»: "
                       f"hay {hay:g} y la venta necesita {cantidad}")

    # El "cambio" solo aplica a ventas normales en efectivo, no a ventas a crédito
    cambio = 0
    if venta.monto_recibido and not venta.es_credito:
        cambio = motor.a_bs(motor.centavos(venta.monto_recibido) - total_c)

    numero = f"V-{ahora_bolivia().strftime('%Y%m%d')}-{str(uuid.uuid4())[:4].upper()}"

    # 1. Crear venta
    nueva_venta = supabase.table("ventas").insert({
        "numero_venta": numero,
        "caja_id": venta.caja_id,
        "subtotal": subtotal,
        "descuento": descuento,
        "total": total,
        "metodo_pago": venta.metodo_pago,
        "monto_recibido": venta.monto_recibido,
        "cambio": cambio,
        "notas": venta.notas,
        "estado": "completada",
        "cliente_id": venta.cliente_id,
        "es_credito": venta.es_credito
    }).execute()

    if not nueva_venta.data:
        raise HTTPException(status_code=500, detail="Error al crear la venta")

    venta_id = nueva_venta.data[0]["id"]

    # 2. El detalle, en una sola llamada. Las columnas de promoción solo se mandan cuando alguna línea
    #    tiene promoción (y entonces se mandan en TODAS: una inserción en lote exige las mismas columnas).
    con_promocion = any(l["promocion_id"] is not None for l in calculo["lineas"])
    detalle_rows = []
    for linea in calculo["lineas"]:
        fila = {
            "venta_id": venta_id,
            "producto_id": linea["producto_id"],
            "nivel_id": linea["nivel_id"],
            "cantidad": linea["cantidad"],
            "precio_unitario": linea["precio_unitario"],
            "precio_compra": linea["precio_compra"],
            "subtotal": linea["subtotal"],
        }
        if con_promocion:
            fila.update({
                "promocion_id": linea["promocion_id"],
                "promocion_nombre": linea["promocion_nombre"],
                "descuento_promo": linea["descuento"],
                "es_regalo": linea["es_regalo"],
            })
        detalle_rows.append(fila)

    # 3. Descontar stock (los regalos también salen del inventario) + registrar movimientos, en 1 llamada
    items_json = [{"nivel_id": n, "cantidad": c} for n, c in necesarias.items()]
    try:
        supabase.table("detalle_ventas").insert(detalle_rows).execute()
        supabase.rpc("procesar_venta_niveles", {"p_items": items_json}).execute()
    except Exception as e:
        _deshacer_venta(venta_id)     # sin detalle o sin stock descontado no hay venta
        if isinstance(e, APIError):
            raise HTTPException(status_code=400, detail=f"No se pudo registrar la venta: {e.message}")
        raise

    # 4. Si es venta a crédito, cargar el saldo pendiente a la cuenta del cliente
    if venta.es_credito and venta.cliente_id:
        saldo_credito = max(0, total - (venta.monto_recibido or 0))
        if saldo_credito > 0:
            supabase.rpc("registrar_cargo_cliente", {
                "p_cliente_id": venta.cliente_id,
                "p_monto": saldo_credito,
                "p_motivo": f"Venta {numero}",
                "p_venta_id": venta_id
            }).execute()

    return {
        "success": True,
        "numero_venta": numero,
        "total": total,
        "cambio": cambio,
        "venta_id": venta_id,
        "ahorro_promos": calculo["ahorro_total"],
        "promos": calculo["promos"],
    }


# ── Rutas CON parámetros dinámicos DESPUÉS ──────────────────────────

@router.get("/{venta_id}")
def get_venta(venta_id: int):
    venta = supabase.table("ventas")\
        .select("*, clientes(nombre)")\
        .eq("id", venta_id)\
        .execute()
    if not venta.data:
        raise HTTPException(status_code=404, detail="Venta no encontrada")

    detalle = supabase.table("detalle_ventas")\
        .select("*, productos(nombre, codigo), producto_niveles(nivel)")\
        .eq("venta_id", venta_id)\
        .execute()

    return {**venta.data[0], "detalle": detalle.data}


@router.get("/{venta_id}/detalle")
def get_detalle_venta(venta_id: int):
    detalles = supabase.table("detalle_ventas")\
        .select("*, productos(nombre, codigo), producto_niveles(nivel)")\
        .eq("venta_id", venta_id)\
        .execute()

    # Compras por fecha: si la línea salió de una compra registrada, se muestra su fecha
    fechas_compra = lotes.fechas_de_lotes(d.get("lote_id") for d in detalles.data)

    items = []
    for d in detalles.data:
        prod = d.get("productos") or {}
        nivel = d.get("producto_niveles") or {}
        precio_compra = d.get("precio_compra") or 0
        items.append({
            "nombre": prod.get("nombre", "Desconocido"),
            "nivel": nivel.get("nivel"),
            "cantidad": d["cantidad"],
            "precio": d["precio_unitario"],
            "subtotal": d["subtotal"],
            "precio_compra": precio_compra,
            "costo_total": round(precio_compra * d["cantidad"], 2),
            "fecha_compra": fechas_compra.get(d.get("lote_id")),
            "promocion": d.get("promocion_nombre"),
            "descuento_promo": d.get("descuento_promo") or 0,
            "es_regalo": bool(d.get("es_regalo")),
        })
    return items


def _agrupar_por_nivel(filas: list) -> list:
    """[{nivel_id, cantidad}] sumando las filas del mismo producto (una promoción puede partirlo en varias líneas)."""
    totales = {}
    for f in filas:
        totales[f["nivel_id"]] = totales.get(f["nivel_id"], 0) + f["cantidad"]
    return [{"nivel_id": n, "cantidad": c} for n, c in totales.items()]


@router.put("/{venta_id}/anular")
def anular_venta(venta_id: int, request: Request):
    venta = supabase.table("ventas")\
        .select("*")\
        .eq("id", venta_id)\
        .execute()
    if not venta.data:
        raise HTTPException(status_code=404, detail="Venta no encontrada")
    if venta.data[0]["estado"] == "anulada":
        raise HTTPException(status_code=400, detail="La venta ya está anulada")

    venta_data = venta.data[0]

    detalle = supabase.table("detalle_ventas")\
        .select("*")\
        .eq("venta_id", venta_id)\
        .execute()

    if detalle.data:
        items_json = _agrupar_por_nivel(detalle.data)
        motivo = f"Anulación venta #{venta_data['numero_venta']}"
        supabase.rpc("revertir_stock_venta_niveles", {"p_items": items_json, "p_motivo": motivo}).execute()

    if venta_data.get("es_credito") and venta_data.get("cliente_id"):
        saldo_cargado = max(0, venta_data["total"] - (venta_data.get("monto_recibido") or 0))
        if saldo_cargado > 0:
            supabase.rpc("registrar_abono_cliente", {
                "p_cliente_id": venta_data["cliente_id"],
                "p_monto": saldo_cargado,
                "p_motivo": f"Reversión por anulación de venta #{venta_data['numero_venta']}"
            }).execute()

    supabase.table("ventas")\
        .update({"estado": "anulada"})\
        .eq("id", venta_id)\
        .execute()

    historial.registrar(
        request, "venta_anulada",
        f"Venta #{venta_data['numero_venta']} · Total {historial.bs(venta_data.get('total'))} · "
        f"{len(detalle.data or [])} producto(s) devueltos al stock",
        modulo="ventas",
        datos={"venta_id": venta_id, "numero_venta": venta_data["numero_venta"], "total": venta_data.get("total")},
    )
    return {"success": True, "mensaje": "Venta anulada y stock revertido"}


def _para_pdf(texto) -> str:
    """El PDF usa la letra básica de fpdf (solo ASCII): se quitan acentos y símbolos raros de los nombres."""
    return unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode("ascii")


_PUNTUACION_PDF = str.maketrans({"–": "-", "—": "-", "‘": "'", "’": "'", "“": '"', "”": '"', "…": "...", "•": "-"})


def _texto_pdf(texto) -> str:
    """Nombres de productos y clientes para el PDF: conserva la ñ y los acentos, y cambia o quita lo que la letra del
    PDF no tiene (guion largo, comillas curvas, emojis), que antes hacía fallar la descarga con un error."""
    return str(texto or "").translate(_PUNTUACION_PDF).encode("latin-1", "ignore").decode("latin-1")


def _puede_ver_costos(request: Request) -> bool:
    """Los precios de compra los ve quien puede entrar a Reportes (ahí ya se muestran en pantalla)."""
    usuario = getattr(request.state, "usuario", None) or {}
    negocio = usuario.get("negocio")
    return bool(negocio) and usuario.get("role") in roles_de_modulo(negocio, "reportes")


def _bs(monto: float) -> str:
    return f"{'- ' if monto < 0 else ''}Bs. {abs(monto):.2f}"


@router.get("/{venta_id}/pdf")
def descargar_pdf_venta(venta_id: int, request: Request, costos: bool = False):
    """Nota de venta en PDF. Sin parámetros es la del cliente (no lleva costos, el POS la usa así).
    Con ?costos=1 es la copia de uso interno que se baja desde Reportes: agrega el precio de compra de cada
    producto (y de qué compra salió), el costo de compra total y la ganancia."""
    from fpdf import FPDF

    if costos and not _puede_ver_costos(request):
        raise HTTPException(status_code=403, detail="No tienes permiso para ver los precios de compra")

    venta = supabase.table("ventas")\
        .select("*, clientes(nombre)")\
        .eq("id", venta_id)\
        .execute()
    if not venta.data:
        raise HTTPException(status_code=404, detail="Venta no encontrada")
    v = venta.data[0]

    detalles = supabase.table("detalle_ventas")\
        .select("*, productos(nombre), producto_niveles(nivel)")\
        .eq("venta_id", venta_id)\
        .execute()

    pdf = FPDF(format="A5")
    pdf.add_page()
    pdf.set_margins(12, 12, 12)
    if costos:
        pdf.set_auto_page_break(True, margin=12)     # abajo, el mismo margen que a los lados: cabe más en cada hoja
    ancho = pdf.w - 24

    pdf.set_fill_color(*textos_pdf()["principal"])
    pdf.rect(0, 0, pdf.w, 30, style="F")
    pdf.set_y(6)
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 8, textos_pdf()["titulo"], ln=True, align="C")
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(0, 6, "Nota de Venta - USO INTERNO (con precios de compra)" if costos else "Nota de Venta", ln=True, align="C")

    pdf.set_y(34)
    pdf.set_text_color(60, 60, 60)
    pdf.set_font("Helvetica", "", 8)
    col = ancho / 2
    metodo_display = "CREDITO" if v.get("es_credito") else v['metodo_pago'].upper()
    pdf.cell(col, 6, f"N. Venta: {v['numero_venta']}")
    pdf.cell(col, 6, f"Fecha: {texto_fecha(v['fecha'], con_hora=True)}", ln=True, align="R")
    pdf.cell(col, 6, f"Metodo: {metodo_display}")
    pdf.cell(col, 6, f"Estado: {v['estado'].upper()}", ln=True, align="R")

    clientes_venta.poner_nombres([v])
    cliente_nombre = _texto_pdf(v.get("cliente_nombre") or clientes_venta.SIN_CLIENTE)
    pdf.set_font("Helvetica", "B", 9)
    pdf.cell(0, 6, f"Cliente: {cliente_nombre}", ln=True)
    pdf.set_font("Helvetica", "", 8)
    pdf.ln(2)

    if costos:
        # Copia interna: una fila por cada compra de la que salió el producto (sin juntarlas) y su precio de compra
        col_prod, col_cant, col_costo, col_precio, col_sub = ancho * 0.38, ancho * 0.09, ancho * 0.17, ancho * 0.17, ancho * 0.19
    else:
        col_prod   = ancho * 0.42
        col_cant   = ancho * 0.13
        col_costo  = 0
        col_precio = ancho * 0.22
        col_sub    = ancho * 0.23
    color_costo = (146, 64, 14)       # el mismo marrón con que la pantalla de Reportes muestra los costos

    def encabezado_tabla():
        pdf.set_fill_color(*textos_pdf()["aviso_fondo"])
        pdf.set_text_color(*textos_pdf()["aviso_texto"])
        pdf.set_font("Helvetica", "B", 8)
        pdf.cell(col_prod,  7, "PRODUCTO",  fill=True)
        pdf.cell(col_cant,  7, "CANT.",     fill=True, align="C")
        if costos:
            pdf.cell(col_costo, 7, "P.COMPRA", fill=True, align="R")
        pdf.cell(col_precio,7, "P.UNIT.",   fill=True, align="R")
        pdf.cell(col_sub,   7, "SUBTOTAL",  fill=True, align="R", ln=True)
        pdf.set_text_color(40, 40, 40)
        pdf.set_font("Helvetica", "", 8)

    alto_fila = 5.6 if costos else 6          # la copia interna es un poco más apretada: caben más productos por hoja

    def hoja_nueva():
        """Una venta larga sigue en otra hoja: se indica de cuál venta es."""
        pdf.add_page()
        pdf.set_font("Helvetica", "I", 8)
        pdf.set_text_color(120, 120, 120)
        pdf.cell(0, 6, f"N. Venta: {v['numero_venta']} (continuacion)", ln=True)
        pdf.ln(1)

    def ajustar(texto, ancho_max):
        """Recorta el texto hasta que quepa en la columna (con la letra que esté puesta)."""
        while len(texto) > 1 and pdf.get_string_width(texto) > ancho_max - 2:
            texto = texto[:-1]
        return texto

    encabezado_tabla()
    fill = False
    filas = detalles.data if costos else lotes.unir_lineas(detalles.data)
    if costos or any(d.get("promocion_nombre") for d in filas):
        filas = sorted(filas, key=lambda d: d.get("id") or 0)    # cada promoción con sus productos juntos
    fechas_compra = lotes.fechas_de_lotes(d.get("lote_id") for d in filas) if costos else {}
    costo_total, faltan_costos = 0.0, False
    promo_abierta, ahorro_promo, ahorro_total = None, 0.0, 0.0

    def cerrar_promo():
        # Una línea chica debajo del grupo: qué promoción fue y cuánto se ahorró
        pdf.set_font("Helvetica", "I", 7)
        pdf.set_text_color(120, 120, 120)
        pdf.cell(ancho, 4.5, _para_pdf(f"   Promo: {promo_abierta[1]} (ahorro Bs. {ahorro_promo:.2f})")[:75], ln=True)
        pdf.set_font("Helvetica", "", 8)
        pdf.set_text_color(40, 40, 40)

    for d in filas:
        promo = (d.get("promocion_id"), d.get("promocion_nombre")) if d.get("promocion_nombre") else None
        if promo_abierta and promo != promo_abierta:
            cerrar_promo()
            promo_abierta, ahorro_promo = None, 0.0
        nombre = _texto_pdf((d.get("productos") or {}).get("nombre", "-"))
        nivel_nombre = _texto_pdf((d.get("producto_niveles") or {}).get("nivel"))
        if costos:
            # el nivel y "(REGALO)" siempre se ven completos: se recorta solo el nombre del producto
            sufijo = (f" ({nivel_nombre})" if nivel_nombre else "") + (" (REGALO)" if d.get("es_regalo") else "")
            nombre = ajustar(ajustar(nombre, col_prod - pdf.get_string_width(sufijo)).rstrip() + sufijo, col_prod)
        else:
            if nivel_nombre:
                nombre = f"{nombre} ({nivel_nombre})"
            if d.get("es_regalo"):
                nombre = f"{_para_pdf(nombre)[:22]} (REGALO)"
            nombre = nombre[:32]
        fecha_compra = fechas_compra.get(d.get("lote_id")) if costos else None
        if costos and pdf.get_y() + alto_fila + (3.4 if fecha_compra else 0) > pdf.page_break_trigger:
            hoja_nueva()                  # sigue en otra hoja con su encabezado de columnas
            encabezado_tabla()
            fill = False
        pdf.set_fill_color(*textos_pdf()["fila"]) if fill else pdf.set_fill_color(255, 255, 255)
        pdf.cell(col_prod,  alto_fila, nombre,                           fill=True)
        pdf.cell(col_cant,  alto_fila, str(d["cantidad"]),               fill=True, align="C")
        if costos:
            precio_compra = float(d.get("precio_compra") or 0)
            costo_total += precio_compra * float(d.get("cantidad") or 0)
            faltan_costos = faltan_costos or not precio_compra
            pdf.set_text_color(*color_costo)
            pdf.cell(col_costo, alto_fila, f"Bs. {precio_compra:.2f}" if precio_compra else "-", fill=True, align="R")
            pdf.set_text_color(40, 40, 40)
        pdf.cell(col_precio, alto_fila, f"Bs. {float(d['precio_unitario']):.2f}", fill=True, align="R")
        pdf.cell(col_sub,   alto_fila, f"Bs. {float(d['subtotal']):.2f}",        fill=True, align="R", ln=True)
        if fecha_compra:
            # debajo de la fila: de qué compra salió (cada compra puede tener otro precio)
            pdf.set_font("Helvetica", "I", 6.5)
            pdf.set_text_color(130, 130, 130)
            pdf.cell(ancho, 3.4, f"    Compra del {texto_fecha(fecha_compra)}", fill=True, ln=True)
            pdf.set_font("Helvetica", "", 8)
            pdf.set_text_color(40, 40, 40)
        fill = not fill
        if promo:
            promo_abierta = promo
            ahorro_promo += float(d.get("descuento_promo") or 0)
            ahorro_total += float(d.get("descuento_promo") or 0)
    if promo_abierta:
        cerrar_promo()

    if costos:
        # El cierre (total, pagos, costo, ganancia y pie) va junto: si no cabe en esta hoja, pasa completo a la siguiente
        necesario = 42
        necesario += 12 if v.get("es_credito") else (6 if v.get("cambio") and float(v["cambio"]) > 0 else 0)
        necesario += 6 if v.get("descuento") and float(v["descuento"]) > 0 else 0
        necesario += 5 if ahorro_total > 0 else 0
        necesario += 4.5 if faltan_costos else 0
        if pdf.get_y() + necesario > pdf.page_break_trigger:
            hoja_nueva()

    pdf.ln(2)
    pdf.set_draw_color(200, 200, 200)
    pdf.set_line_width(0.3)
    pdf.line(12, pdf.get_y(), pdf.w - 12, pdf.get_y())
    pdf.ln(3)

    if ahorro_total > 0:
        # Informativo: los precios de arriba ya traen el ahorro, no se resta otra vez
        pdf.set_font("Helvetica", "I", 8)
        pdf.set_text_color(100, 100, 100)
        pdf.cell(ancho - col_sub, 5, "Ahorro con promociones (ya incluido):", align="R")
        pdf.cell(col_sub, 5, f"Bs. {ahorro_total:.2f}", align="R", ln=True)

    if v.get("descuento") and float(v["descuento"]) > 0:
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(100, 100, 100)
        pdf.cell(ancho - col_sub, 6, "Descuento:", align="R")
        pdf.cell(col_sub, 6, f"- Bs. {float(v['descuento']):.2f}", align="R", ln=True)

    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(*textos_pdf()["acento"])
    pdf.cell(ancho - col_sub, 8, "TOTAL:", align="R")
    pdf.set_text_color(40, 40, 40)
    pdf.cell(col_sub, 8, f"Bs. {float(v['total']):.2f}", align="R", ln=True)

    if v.get("es_credito"):
        pagado = float(v.get("monto_recibido") or 0)
        pendiente = max(0.0, float(v["total"]) - pagado)
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(100, 100, 100)
        pdf.cell(ancho - col_sub, 6, "Pagado ahora:", align="R")
        pdf.cell(col_sub, 6, f"Bs. {pagado:.2f}", align="R", ln=True)
        pdf.set_text_color(200, 0, 0)
        pdf.cell(ancho - col_sub, 6, "Queda a credito:", align="R")
        pdf.cell(col_sub, 6, f"Bs. {pendiente:.2f}", align="R", ln=True)
    elif v.get("cambio") and float(v["cambio"]) > 0:
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(100, 100, 100)
        pdf.cell(ancho - col_sub, 6, "Cambio:", align="R")
        pdf.cell(col_sub, 6, f"Bs. {float(v['cambio']):.2f}", align="R", ln=True)

    if costos:
        # Lo que costó lo vendido y lo que quedó de ganancia (el total ya trae el descuento)
        costo_total = round(costo_total, 2)
        pdf.ln(1)
        pdf.set_draw_color(200, 200, 200)
        pdf.set_line_width(0.3)
        pdf.line(12, pdf.get_y(), pdf.w - 12, pdf.get_y())
        pdf.ln(1)
        pdf.set_font("Helvetica", "B", 9)
        pdf.set_text_color(*color_costo)
        pdf.cell(ancho - col_sub, 6, "Costo de compra de lo vendido:", align="R")
        pdf.cell(col_sub, 6, _bs(costo_total), align="R", ln=True)
        if v.get("estado") == "anulada":
            pdf.set_font("Helvetica", "I", 8)
            pdf.set_text_color(200, 0, 0)
            pdf.cell(0, 5, "Venta anulada: no cuenta en las ganancias de los reportes.", ln=True, align="R")
        else:
            ganancia = round(float(v["total"]) - costo_total, 2)
            pdf.set_text_color(*((0, 120, 60) if ganancia >= 0 else (200, 0, 0)))
            pdf.cell(ancho - col_sub, 6, "Ganancia de esta venta:", align="R")
            pdf.cell(col_sub, 6, _bs(ganancia), align="R", ln=True)
        if faltan_costos:
            pdf.set_font("Helvetica", "I", 7)
            pdf.set_text_color(120, 120, 120)
            pdf.cell(0, 4.5, "(-) producto sin precio de compra registrado: cuenta como Bs. 0.00 en el costo.", ln=True, align="R")

    pdf.ln(3 if costos else 5)
    pdf.set_draw_color(*textos_pdf()["principal"])
    pdf.set_line_width(0.5)
    pdf.line(12, pdf.get_y(), pdf.w - 12, pdf.get_y())
    pdf.ln(4)

    pdf.set_font("Helvetica", "I", 8)
    pdf.set_text_color(120, 120, 120)
    pdf.cell(0, 5, "Copia de uso interno: no entregar al cliente" if costos else "Gracias por su compra!", ln=True, align="C")
    if not costos:
        pdf.cell(0, 5, f"{textos_pdf()['nombre']} - {textos_pdf()['pie']}", ln=True, align="C")

    buffer = io.BytesIO(pdf.output())
    return StreamingResponse(
        buffer,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=Venta_{v['numero_venta']}{'_con_costos' if costos else ''}.pdf"}
    )