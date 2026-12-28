"""
Motor de promociones y combos.

Es una función PURA: recibe el carrito, las promociones vigentes y los datos de cada
producto (precio, costo, stock) y devuelve las líneas de venta ya con las promociones
aplicadas. No toca la base de datos ni la red, así que se prueba solo con números, y es
EXACTAMENTE el mismo cálculo que usa el POS para mostrar el total y el servidor para
cobrar (app/promociones_db.py).

Todo el dinero se calcula en centavos enteros: nunca hay diferencias de redondeo y la
suma de las líneas da siempre el total al centavo.

Una promoción siempre dice: "si el cliente lleva A (y B...), recibe C".
  · regalo     lleva A y B  →  se agregan C gratis (con su stock y su costo reales)
  · combo      lleva A y B  →  ese conjunto cuesta un precio fijo
  · descuento  lleva A (x N) →  un porcentaje, un monto en Bs. o unidades gratis (2x1, 3x2)

Reglas que no cambian:
  · Cada unidad del carrito entra en UNA sola promoción. Si dos podrían usar las mismas
    unidades, se aplica primero la que más ahorra al cliente en esa venta (si empatan,
    la de mayor prioridad y luego la más antigua).
  · Solo entran a promociones las unidades que se venden al precio de lista; si alguien
    cambió el precio a mano, esa línea queda como está.
  · Un regalo necesita stock: si no alcanza, la promo se aplica menos veces (o ninguna) y
    se avisa.
"""
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

TIPOS = ("regalo", "combo", "descuento")
MODOS_DESCUENTO = ("porcentaje", "monto", "gratis")
NOMBRES_DIA = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]   # isoweekday 1..7


# ── Dinero ────────────────────────────────────────────────────────────
def centavos(valor) -> int:
    """Bs (número o texto) → centavos enteros. El medio centavo se redondea hacia arriba."""
    if valor is None or valor == "":
        return 0
    try:
        return int((Decimal(str(valor)) * 100).to_integral_value(rounding=ROUND_HALF_UP))
    except (InvalidOperation, ValueError):
        raise ValueError(f"Monto no válido: {valor!r}")


def a_bs(c: int) -> float:
    return round(c / 100.0, 2)


def repartir(total: int, pesos: dict) -> dict:
    """Reparte `total` centavos entre las claves de `pesos` en proporción a su peso, sin perder
    ni inventar ni un centavo. Los centavos sueltos van a quien tiene el mayor resto."""
    suma = sum(pesos.values())
    if total <= 0 or suma <= 0:
        return {k: 0 for k in pesos}
    reparto = {k: (total * p) // suma for k, p in pesos.items()}
    sobran = total - sum(reparto.values())
    orden = sorted(pesos, key=lambda k: (-((total * pesos[k]) % suma), -pesos[k], str(k)))
    for k in orden[:sobran]:
        reparto[k] += 1
    return reparto


def _mas_baratas(consumo: dict, precios: dict, cuantas: int) -> dict:
    """De las unidades en `consumo` ({nivel: cantidad}), cuáles son las `cuantas` más baratas → {nivel: cantidad}."""
    libres, restante = {}, cuantas
    for n in sorted(consumo, key=lambda n: (precios[n], n)):
        if restante <= 0:
            break
        tomar = min(consumo[n], restante)
        if tomar > 0:
            libres[n] = tomar
            restante -= tomar
    return libres


# ── Cuándo está vigente una promoción ─────────────────────────────────
def _como_hora(valor):
    if valor in (None, ""):
        return None
    if isinstance(valor, time):
        return valor
    partes = str(valor).split(":")
    return time(int(partes[0]), int(partes[1]), int(partes[2]) if len(partes) > 2 else 0)


def _como_fecha(valor):
    if valor in (None, ""):
        return None
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    return date.fromisoformat(str(valor)[:10])


def _dia_efectivo(promo, ahora):
    """(vigente_por_horario, día al que pertenece este momento).
    Una promo de 22:00 a 02:00 cruza la medianoche: a la 01:00 del sábado todavía es la del viernes."""
    hora, dia = ahora.time(), ahora.date()
    inicio, fin = _como_hora(promo.get("hora_inicio")), _como_hora(promo.get("hora_fin"))
    if inicio and fin and inicio == fin:
        inicio = fin = None
    if inicio and fin and inicio > fin:
        if hora >= inicio:
            return True, dia
        if hora < fin:
            return True, dia - timedelta(days=1)
        return False, dia
    if inicio and hora < inicio:
        return False, dia
    if fin and hora >= fin:
        return False, dia
    return True, dia


def esta_vigente(promo, ahora) -> bool:
    if not promo.get("activa", True):
        return False
    en_horario, dia = _dia_efectivo(promo, ahora)
    if not en_horario:
        return False
    desde, hasta = _como_fecha(promo.get("fecha_inicio")), _como_fecha(promo.get("fecha_fin"))
    if desde and dia < desde:
        return False
    if hasta and dia > hasta:
        return False
    dias = [int(d) for d in (promo.get("dias_semana") or [])]
    if dias and dia.isoweekday() not in dias:
        return False
    return True


def estado_promo(promo, ahora) -> str:
    """pausada · vencida · programada · fuera_de_horario · vigente (para mostrarlo en la lista del admin)."""
    if not promo.get("activa", True):
        return "pausada"
    hoy = ahora.date()
    desde, hasta = _como_fecha(promo.get("fecha_inicio")), _como_fecha(promo.get("fecha_fin"))
    if hasta and hoy > hasta:
        return "vencida"
    if desde and hoy < desde:
        return "programada"
    return "vigente" if esta_vigente(promo, ahora) else "fuera_de_horario"


# ── Textos para personas ──────────────────────────────────────────────
def _nombre_de(info) -> str:
    nombre = info.get("nombre") or "Producto"
    nivel = info.get("nivel")
    return f"{nombre} ({nivel})" if nivel else nombre


def _texto_items(items: dict, niveles: dict) -> str:
    return " + ".join(
        f"{c} {_nombre_de(niveles[n])}" if n in niveles else f"{c} producto eliminado" for n, c in items.items()
    )


def agrupar_items(promo) -> tuple:
    """({nivel: cantidad} de lo que lleva, {nivel: cantidad} de lo que recibe). Une los repetidos."""
    lleva, regalo = defaultdict(int), defaultdict(int)
    for it in promo.get("items") or []:
        destino = lleva if it.get("rol") == "lleva" else regalo
        destino[int(it["nivel_id"])] += int(it["cantidad"])
    return dict(lleva), dict(regalo)


def texto_regla(promo, niveles) -> str:
    lleva, regalo = agrupar_items(promo)
    quien = _texto_items(lleva, niveles)
    tipo = promo.get("tipo")
    if tipo == "regalo":
        return f"Si lleva {quien} → recibe gratis {_texto_items(regalo, niveles)}"
    if tipo == "combo":
        return f"{quien} por Bs. {float(promo.get('precio_combo') or 0):.2f}"
    modo, valor = promo.get("descuento_modo"), float(promo.get("descuento_valor") or 0)
    if modo == "porcentaje":
        return f"Si lleva {quien} → {valor:g}% de descuento"
    if modo == "monto":
        return f"Si lleva {quien} → Bs. {valor:.2f} de descuento"
    if modo == "gratis":
        g = int(valor)
        if len(lleva) == 1:
            n, c = next(iter(lleva.items()))
            nombre = _nombre_de(niveles[n]) if n in niveles else "producto eliminado"
            return f"Lleva {c} {nombre}, paga {c - g}"
        return f"Si lleva {quien} → {g} gratis (la más barata)"
    return quien


def _texto_dias(dias) -> str:
    dias = sorted(set(dias))
    if len(dias) >= 3 and dias == list(range(dias[0], dias[-1] + 1)):
        return f"{NOMBRES_DIA[dias[0] - 1]} a {NOMBRES_DIA[dias[-1] - 1]}"
    return ", ".join(NOMBRES_DIA[d - 1] for d in dias)


def texto_vigencia(promo) -> str:
    partes = []
    desde, hasta = _como_fecha(promo.get("fecha_inicio")), _como_fecha(promo.get("fecha_fin"))
    if desde and hasta:
        partes.append(f"Del {desde:%d/%m/%Y} al {hasta:%d/%m/%Y}")
    elif desde:
        partes.append(f"Desde el {desde:%d/%m/%Y}")
    elif hasta:
        partes.append(f"Hasta el {hasta:%d/%m/%Y}")
    dias = [int(d) for d in (promo.get("dias_semana") or [])]
    if dias and len(set(dias)) < 7:
        partes.append(_texto_dias(dias))
    inicio, fin = _como_hora(promo.get("hora_inicio")), _como_hora(promo.get("hora_fin"))
    if inicio and fin and inicio != fin:
        partes.append(f"{inicio:%H:%M}–{fin:%H:%M}")
    elif inicio and not fin:
        partes.append(f"Desde las {inicio:%H:%M}")
    elif fin and not inicio:
        partes.append(f"Hasta las {fin:%H:%M}")
    return " · ".join(partes) or "Siempre"


def alertas_de_configuracion(promo, niveles) -> list:
    """Avisos para el admin sobre una promo mal armada o que no conviene (no impiden guardarla)."""
    lleva, regalo = agrupar_items(promo)
    avisos = []
    if any(n not in niveles or niveles[n].get("activo") is False for n in list(lleva) + list(regalo)):
        avisos.append("Usa un producto que ya no existe o fue eliminado; mientras tanto no se aplica.")
        return avisos
    lista = {n: centavos(niveles[n].get("precio_venta")) for n in list(lleva) + list(regalo)}
    base = sum(c * lista[n] for n, c in lleva.items())
    costo = sum(c * centavos(niveles[n].get("precio_compra")) for n, c in lleva.items())
    if promo.get("tipo") == "combo":
        precio = centavos(promo.get("precio_combo"))
        if precio >= base:
            avisos.append(f"El precio del combo (Bs. {a_bs(precio):.2f}) no es menor al precio normal (Bs. {a_bs(base):.2f}): no da ningún ahorro y no se aplica.")
        elif precio < costo:
            avisos.append(f"Se vende por debajo del costo (Bs. {a_bs(costo):.2f}): pierdes dinero en cada combo.")
    return avisos


def nota_de_costo(promo, niveles):
    """Lo que le cuesta al negocio cada vez que se regala algo (solo para el admin), o None si no aplica."""
    if promo.get("tipo") != "regalo":
        return None
    lleva, regalo = agrupar_items(promo)
    if any(n not in niveles for n in regalo):
        return None
    costo = sum(c * centavos(niveles[n].get("precio_compra")) for n, c in regalo.items())
    return f"Cada vez que se regala te cuesta Bs. {a_bs(costo):.2f}." if costo else None


# ── El cálculo ────────────────────────────────────────────────────────
def _evaluar(promo, lleva, regalo, disponible, stock_libre, lista):
    """Cuántas veces se puede aplicar ahora la promo y cuánto ahorra cada vez. None si no aplica."""
    k_ideal = min(disponible.get(n, 0) // c for n, c in lleva.items())
    limite = promo.get("limite_por_venta")
    if limite:
        k_ideal = min(k_ideal, int(limite))
    if k_ideal <= 0:
        return None
    base = sum(c * lista[n] for n, c in lleva.items())
    tipo, k, sin_stock = promo["tipo"], k_ideal, []
    descuento = 0
    if tipo == "regalo":
        if not regalo:
            return None
        for n, c in regalo.items():
            alcanza = max(0, stock_libre.get(n, 0)) // c
            if alcanza < k_ideal:
                sin_stock.append(n)
            k = min(k, alcanza)
        valor = sum(c * lista[n] for n, c in regalo.items())
    else:
        if tipo == "combo":
            descuento = base - centavos(promo.get("precio_combo"))
        else:
            modo, v = promo.get("descuento_modo"), promo.get("descuento_valor")
            if modo == "porcentaje":
                descuento = int((Decimal(base) * Decimal(str(v)) / 100).to_integral_value(rounding=ROUND_HALF_UP))
            elif modo == "monto":
                descuento = min(centavos(v), base)
            elif modo == "gratis":
                libres = _mas_baratas(lleva, lista, int(Decimal(str(v))))
                descuento = sum(q * lista[n] for n, q in libres.items())
            else:
                return None
        if descuento <= 0:
            return None
        valor = descuento
    return {"k_ideal": k_ideal, "k": k, "valor": valor, "descuento": descuento, "sin_stock": sin_stock}


def _asignar_descuento(promo, lleva, k, descuento_por_vez, lista) -> dict:
    """Qué parte del descuento le toca a cada producto de la promo (en centavos)."""
    if promo["tipo"] == "regalo":
        return {n: 0 for n in lleva}
    if promo["tipo"] == "descuento" and promo.get("descuento_modo") == "gratis":
        libres = _mas_baratas({n: k * c for n, c in lleva.items()}, lista, int(Decimal(str(promo["descuento_valor"]))) * k)
        return {n: libres.get(n, 0) * lista[n] for n in lleva}
    return repartir(k * descuento_por_vez, {n: k * c * lista[n] for n, c in lleva.items()})


def calcular(lineas, promos, niveles, excluidas=()) -> dict:
    """
    lineas   : [{"nivel_id", "cantidad", "precio_unitario" (None = precio de lista)}]
    promos   : promociones YA vigentes: {"id","nombre","tipo","precio_combo","descuento_modo","descuento_valor",
               "prioridad","limite_por_venta","items":[{"rol","nivel_id","cantidad"}]}
    niveles  : {nivel_id: {"producto_id","nombre","codigo","nivel","precio_venta","precio_compra","stock","activo"}}
               (tiene que traer TODOS los niveles del carrito y de las promos)
    excluidas: ids de promociones que el cajero decidió no aplicar

    Devuelve {"lineas","subtotal","descuento_promos","valor_regalos","ahorro_total","promos","avisos"}.
    Cada línea: nivel_id, producto_id, nombre, codigo, nivel, cantidad, precio_unitario, precio_compra,
    descuento, subtotal (ya con la promo), promocion_id, promocion_nombre, es_regalo.
    """
    excluidas = {int(x) for x in (excluidas or ())}
    lista = {n: centavos(i.get("precio_venta")) for n, i in niveles.items()}
    avisos = []

    # 1) Unir las líneas del carrito que son el mismo producto al mismo precio
    juntas, orden = {}, []
    for l in lineas:
        n, q = int(l["nivel_id"]), int(l["cantidad"])
        if q <= 0:
            continue
        precio = lista[n] if l.get("precio_unitario") is None else centavos(l["precio_unitario"])
        if (n, precio) not in juntas:
            juntas[(n, precio)] = 0
            orden.append((n, precio))
        juntas[(n, precio)] += q

    # 2) Qué unidades pueden entrar a promociones y cuánto stock queda libre para regalar
    disponible, en_carrito = defaultdict(int), defaultdict(int)
    for (n, precio), q in juntas.items():
        en_carrito[n] += q
        if precio == lista[n]:
            disponible[n] += q
    stock_libre = {n: int(i.get("stock") or 0) - en_carrito.get(n, 0) for n, i in niveles.items()}

    # 3) Promociones candidatas
    candidatas = []
    for p in sorted(promos, key=lambda p: p.get("id") or 0):
        if p.get("id") in excluidas or p.get("tipo") not in TIPOS:
            continue
        lleva, regalo = agrupar_items(p)
        if not lleva:
            continue
        if any(n not in niveles or niveles[n].get("activo") is False for n in list(lleva) + list(regalo)):
            continue
        candidatas.append((p, lleva, regalo))

    # 4) Elegir de a una la que más ahorra, aplicarla las veces que se pueda y repetir con lo que sobre
    aplicadas = []
    while candidatas:
        mejor, mejor_clave, descartar = None, None, []
        for cand in candidatas:
            p, lleva, regalo = cand
            ev = _evaluar(p, lleva, regalo, disponible, stock_libre, lista)
            if ev is None:
                descartar.append(cand)
                continue
            if ev["k"] <= 0:
                faltan = ", ".join(_nombre_de(niveles[n]) for n in ev["sin_stock"])
                avisos.append(f"La promo «{p['nombre']}» no se aplicó: no hay stock suficiente de {faltan} para regalar.")
                descartar.append(cand)
                continue
            clave = (ev["k"] * ev["valor"], p.get("prioridad") or 0, -(p.get("id") or 0))
            if mejor is None or clave > mejor_clave:
                mejor, mejor_clave = (cand, ev), clave
        for cand in descartar:
            candidatas.remove(cand)
        if mejor is None:
            break
        (p, lleva, regalo), ev = mejor
        candidatas.remove((p, lleva, regalo))
        k = ev["k"]
        if k < ev["k_ideal"]:
            faltan = ", ".join(_nombre_de(niveles[n]) for n in ev["sin_stock"])
            avisos.append(f"La promo «{p['nombre']}» se aplicó {k} de {ev['k_ideal']} veces: no hay más stock de {faltan}.")
        for n, c in lleva.items():
            disponible[n] -= k * c
        if p["tipo"] == "regalo":
            for n, c in regalo.items():
                stock_libre[n] -= k * c
        aplicadas.append({
            "promo": p, "k": k, "lleva": lleva,
            "regalo": regalo if p["tipo"] == "regalo" else {},
            "asignado": _asignar_descuento(p, lleva, k, ev["descuento"], lista),
        })

    # 5) Armar las líneas finales: primero lo que quedó sin promo, luego cada promo con sus productos y regalos
    def linea(n, cantidad, precio_c, descuento_c, promo=None, es_regalo=False):
        info = niveles[n]
        return {
            "nivel_id": n, "producto_id": info.get("producto_id"), "nombre": info.get("nombre"),
            "codigo": info.get("codigo"), "nivel": info.get("nivel"), "cantidad": cantidad,
            "precio_unitario": a_bs(precio_c), "precio_compra": info.get("precio_compra") or 0,
            "descuento": a_bs(descuento_c), "subtotal": a_bs(cantidad * precio_c - descuento_c),
            "_subtotal_c": cantidad * precio_c - descuento_c, "_descuento_c": descuento_c,
            "promocion_id": promo["id"] if promo else None,
            "promocion_nombre": promo["nombre"] if promo else None,
            "es_regalo": es_regalo,
        }

    consumido = defaultdict(int)
    for ap in aplicadas:
        for n, c in ap["lleva"].items():
            consumido[n] += ap["k"] * c
    salida = []
    for (n, precio) in orden:
        q = juntas[(n, precio)]
        if precio == lista[n]:
            usar = min(q, consumido.get(n, 0))
            consumido[n] = consumido.get(n, 0) - usar
            q -= usar
        if q > 0:
            salida.append(linea(n, q, precio, 0))

    resumen, desc_total, regalos_total = [], 0, 0
    for ap in aplicadas:
        p, k = ap["promo"], ap["k"]
        descuento_ap, valor_regalos_ap, regalos = 0, 0, []
        for n, c in ap["lleva"].items():
            d = ap["asignado"].get(n, 0)
            salida.append(linea(n, k * c, lista[n], d, p))
            descuento_ap += d
        for n, c in ap["regalo"].items():
            valor = k * c * lista[n]
            salida.append(linea(n, k * c, lista[n], valor, p, es_regalo=True))
            valor_regalos_ap += valor
            regalos.append({"nivel_id": n, "nombre": _nombre_de(niveles[n]), "cantidad": k * c})
        desc_total += descuento_ap
        regalos_total += valor_regalos_ap
        resumen.append({
            "id": p.get("id"), "nombre": p["nombre"], "tipo": p["tipo"], "veces": k,
            "descuento": a_bs(descuento_ap), "valor_regalos": a_bs(valor_regalos_ap),
            "ahorro": a_bs(descuento_ap + valor_regalos_ap), "regalos": regalos,
        })

    subtotal_c = sum(l["_subtotal_c"] for l in salida)
    for l in salida:
        del l["_subtotal_c"], l["_descuento_c"]
    return {
        "lineas": salida,
        "subtotal": a_bs(subtotal_c),
        "descuento_promos": a_bs(desc_total),
        "valor_regalos": a_bs(regalos_total),
        "ahorro_total": a_bs(desc_total + regalos_total),
        "promos": resumen,
        "avisos": avisos,
    }
