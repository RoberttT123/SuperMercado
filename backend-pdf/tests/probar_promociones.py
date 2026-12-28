"""
Prueba automática del motor de promociones (app/promociones_motor.py).

No usa base de datos ni red: son solo números. Comprueba los casos de la licorería
(ron + Coca-Cola → hielo, combos, 2x1, descuentos), que el dinero cuadre al centavo
y, con miles de carritos y promociones al azar, que se cumplan siempre las reglas:

  · nunca se cobra más que el precio de lista ni menos de 0;
  · la suma de las líneas es el subtotal exacto;
  · cada unidad del carrito aparece una sola vez (no se aplican dos promos a la misma);
  · nunca se regala más de lo que hay en stock;
  · el resultado es el mismo sin importar el orden en que se escaneó.

Se corre desde la carpeta backend-pdf:   python tests/probar_promociones.py
"""
import os
import random
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import promociones_motor as m  # noqa: E402

RESULTADOS = []


def chequeo(nombre, condicion, detalle=""):
    RESULTADOS.append((nombre, bool(condicion), detalle))
    print(("  OK   " if condicion else "  FALLA") + f" {nombre}" + (f"  → {detalle}" if (detalle and not condicion) else ""))


def nivel(i, producto_id, nombre, nivel_nombre, pv, pc, stock, activo=True):
    return {"producto_id": producto_id, "nombre": nombre, "codigo": f"COD{i}", "nivel": nivel_nombre,
            "precio_venta": pv, "precio_compra": pc, "stock": stock, "activo": activo}


def tienda():
    """La licorería de ejemplo (los mismos ids que usa la prueba visual)."""
    return {
        12: nivel(12, 1, "Cerveza Paceña 620ml", "unidad", 15.0, 9.8, 30),
        11: nivel(11, 1, "Cerveza Paceña 620ml", "jaba", 144.0, 118.0, 14),
        22: nivel(22, 2, "Ron Abuelo Añejo 750ml", "unidad", 120.0, 90.0, 11),
        32: nivel(32, 3, "Coca-Cola 2L", "unidad", 12.0, 8.0, 20),
        41: nivel(41, 4, "Hielo en bolsa 5kg", "bolsa", 15.0, 9.0, 25),
        51: nivel(51, 5, "Fernet 750ml", "unidad", 80.0, 60.0, 10),
    }


def promo(id_, nombre, tipo, lleva, regalo=(), **extra):
    items = [{"rol": "lleva", "nivel_id": n, "cantidad": c} for n, c in lleva]
    items += [{"rol": "regalo", "nivel_id": n, "cantidad": c} for n, c in regalo]
    return {"id": id_, "nombre": nombre, "tipo": tipo, "items": items, "activa": True, **extra}


def carrito(*pares):
    return [{"nivel_id": n, "cantidad": q} for n, q in pares]


def cents(x):
    return round(x * 100)


def lineas_de(r, nivel_id):
    return [l for l in r["lineas"] if l["nivel_id"] == nivel_id]


def total_unidades(r, nivel_id):
    return sum(l["cantidad"] for l in lineas_de(r, nivel_id))


# ═════════════════════════════════════════════════════════════════════
print("\n1) Regalo al comprar: ron + Coca-Cola → hielo gratis")
RON_COCA_HIELO = promo(1, "Ron + Coca = Hielo", "regalo", lleva=[(22, 1), (32, 1)], regalo=[(41, 1)])
r = m.calcular(carrito((22, 1), (32, 1)), [RON_COCA_HIELO], tienda())
hielo = lineas_de(r, 41)
chequeo("1a agrega 1 hielo gratis", len(hielo) == 1 and hielo[0]["cantidad"] == 1 and hielo[0]["es_regalo"] and hielo[0]["subtotal"] == 0)
chequeo("1b el hielo trae su precio de lista y el descuento completo", hielo[0]["precio_unitario"] == 15.0 and hielo[0]["descuento"] == 15.0)
chequeo("1c el hielo conserva su COSTO (la utilidad lo cuenta)", hielo[0]["precio_compra"] == 9.0)
chequeo("1d el total es solo ron + coca (Bs. 132)", r["subtotal"] == 132.0, str(r["subtotal"]))
chequeo("1e ahorro: Bs. 15 en regalos y 0 en descuentos", r["valor_regalos"] == 15.0 and r["descuento_promos"] == 0 and r["ahorro_total"] == 15.0)
chequeo("1f el ron y la coca siguen a precio completo", [l["subtotal"] for l in lineas_de(r, 22) + lineas_de(r, 32)] == [120.0, 12.0])
chequeo("1g el resumen dice 1 vez y nombra el regalo", r["promos"][0]["veces"] == 1 and r["promos"][0]["regalos"][0]["cantidad"] == 1)

r = m.calcular(carrito((22, 2), (32, 3)), [RON_COCA_HIELO], tienda())
chequeo("1h 2 rones + 3 cocas → 2 hielos (una por cada par)", total_unidades(r, 41) == 2)
chequeo("1i las 3 cocas siguen cobrándose (36) y los 2 rones (240)", r["subtotal"] == 276.0, str(r["subtotal"]))

r = m.calcular(carrito((22, 1)), [RON_COCA_HIELO], tienda())
chequeo("1j solo ron: no hay regalo", total_unidades(r, 41) == 0 and r["subtotal"] == 120.0)

r = m.calcular(carrito((22, 1), (32, 1)), [RON_COCA_HIELO], tienda(), excluidas=[1])
chequeo("1k si el cajero la quita, no se regala", total_unidades(r, 41) == 0 and r["promos"] == [])

otra = promo(2, "Solo 1 por venta", "regalo", lleva=[(22, 1)], regalo=[(41, 1)], limite_por_venta=1)
r = m.calcular(carrito((22, 3)), [otra], tienda())
chequeo("1l 'máximo 1 por venta' se respeta con 3 rones", total_unidades(r, 41) == 1)

t = tienda(); t[41]["stock"] = 1
r = m.calcular(carrito((22, 3), (32, 3)), [RON_COCA_HIELO], t)
chequeo("1m con stock de hielo 1 solo se regala 1 (de 3) y se avisa", total_unidades(r, 41) == 1 and any("1 de 3" in a for a in r["avisos"]), str(r["avisos"]))
t[41]["stock"] = 0
r = m.calcular(carrito((22, 1), (32, 1)), [RON_COCA_HIELO], t)
chequeo("1n sin stock de hielo no se aplica y se avisa", total_unidades(r, 41) == 0 and r["subtotal"] == 132.0 and len(r["avisos"]) == 1)
t[41]["stock"] = 3
r = m.calcular(carrito((22, 1), (32, 1), (41, 3)), [RON_COCA_HIELO], t)
chequeo("1o si el cliente ya compra 3 hielos (todo el stock), no queda hielo para regalar", total_unidades(r, 41) == 3 and all(not l["es_regalo"] for l in r["lineas"]))

t = tienda(); t[41]["activo"] = False
r = m.calcular(carrito((22, 1), (32, 1)), [RON_COCA_HIELO], t)
chequeo("1p un regalo eliminado del catálogo desactiva la promo", total_unidades(r, 41) == 0 and r["subtotal"] == 132.0)

# ═════════════════════════════════════════════════════════════════════
print("\n2) Combo a precio fijo")
COMBO = promo(3, "Combo Fernet + 2 Coca", "combo", lleva=[(51, 1), (32, 2)], precio_combo=95.0)
r = m.calcular(carrito((51, 1), (32, 2)), [COMBO], tienda())
chequeo("2a el combo cuesta exactamente 95", r["subtotal"] == 95.0, str(r["subtotal"]))
chequeo("2b el ahorro es 9 (104 - 95)", r["descuento_promos"] == 9.0)
desc = [l["descuento"] for l in r["lineas"]]
chequeo("2c el descuento se reparte entre los dos productos y suma 9.00 exacto", cents(sum(desc)) == 900 and len(desc) == 2, str(desc))
chequeo("2d el reparto es proporcional (80/104 y 24/104 de 9.00 → 6.92 y 2.08)", sorted(desc) == [2.08, 6.92], str(desc))
chequeo("2e cada línea conserva el precio de lista y los subtotales suman 95", cents(sum(l["subtotal"] for l in r["lineas"])) == 9500)

r = m.calcular(carrito((51, 2), (32, 5)), [COMBO], tienda())
chequeo("2f 2 fernet + 5 cocas → 2 combos (190) + 1 coca suelta (12)", r["subtotal"] == 202.0 and r["promos"][0]["veces"] == 2, str(r["subtotal"]))
chequeo("2g la coca suelta aparece como línea sin promo", any(l["nivel_id"] == 32 and l["promocion_id"] is None and l["cantidad"] == 1 for l in r["lineas"]))

r = m.calcular(carrito((51, 1), (32, 1)), [COMBO], tienda())
chequeo("2h con una sola coca el combo no se completa", r["promos"] == [] and r["subtotal"] == 92.0)

malo = promo(4, "Combo que no ahorra", "combo", lleva=[(51, 1)], precio_combo=80.0)
r = m.calcular(carrito((51, 1)), [malo], tienda())
chequeo("2i un combo igual al precio normal no se aplica", r["promos"] == [] and r["subtotal"] == 80.0)

treinta = promo(5, "3 cervezas por 30", "combo", lleva=[(12, 3)], precio_combo=30.0)
r = m.calcular(carrito((12, 7)), [treinta], tienda())
chequeo("2j '3 cervezas por Bs. 30' con 7 → 2 promos (60) + 1 normal (15)", r["subtotal"] == 75.0, str(r["subtotal"]))

# ═════════════════════════════════════════════════════════════════════
print("\n3) Descuento por cantidad")
DOSXUNO = promo(6, "2x1 en cerveza", "descuento", lleva=[(12, 2)], descuento_modo="gratis", descuento_valor=1)
r = m.calcular(carrito((12, 2)), [DOSXUNO], tienda())
chequeo("3a 2x1: 2 cervezas cuestan 15", r["subtotal"] == 15.0 and r["descuento_promos"] == 15.0)
r = m.calcular(carrito((12, 5)), [DOSXUNO], tienda())
chequeo("3b 2x1 con 5 cervezas → 2 gratis, pagas 3 (45)", r["subtotal"] == 45.0 and r["promos"][0]["veces"] == 2)

TRESXDOS = promo(7, "3x2 mezclado", "descuento", lleva=[(12, 1), (32, 1), (41, 1)], descuento_modo="gratis", descuento_valor=1)
r = m.calcular(carrito((12, 1), (32, 1), (41, 1)), [TRESXDOS], tienda())
chequeo("3c 3x2 con precios distintos regala la unidad MÁS BARATA (coca 12)", r["subtotal"] == 30.0 and r["descuento_promos"] == 12.0, str(r["subtotal"]))

DIEZ = promo(8, "10% si llevas 6 cervezas", "descuento", lleva=[(12, 6)], descuento_modo="porcentaje", descuento_valor=10)
r = m.calcular(carrito((12, 6)), [DIEZ], tienda())
chequeo("3d 10% de 90 → paga 81", r["subtotal"] == 81.0 and r["descuento_promos"] == 9.0)
r = m.calcular(carrito((12, 5)), [DIEZ], tienda())
chequeo("3e con 5 cervezas no llega al mínimo", r["promos"] == [] and r["subtotal"] == 75.0)
r = m.calcular(carrito((12, 13)), [DIEZ], tienda())
chequeo("3f con 13 → 2 veces (12 con 10%) + 1 normal", r["promos"][0]["veces"] == 2 and r["subtotal"] == 162.0 + 15.0, str(r["subtotal"]))

MONTO = promo(9, "Bs. 20 menos en 2 rones", "descuento", lleva=[(22, 2)], descuento_modo="monto", descuento_valor=20)
r = m.calcular(carrito((22, 2)), [MONTO], tienda())
chequeo("3g Bs. 20 de descuento → 220", r["subtotal"] == 220.0)
enorme = promo(10, "Descuento mayor al precio", "descuento", lleva=[(32, 1)], descuento_modo="monto", descuento_valor=999)
r = m.calcular(carrito((32, 1)), [enorme], tienda())
chequeo("3h el descuento nunca deja una línea en negativo (tope = lo que cuesta)", r["subtotal"] == 0.0 and r["lineas"][0]["subtotal"] == 0.0)
r = m.calcular(carrito((12, 1)), [promo(11, "Centavos", "descuento", lleva=[(12, 1)], descuento_modo="porcentaje", descuento_valor=33.33)], tienda())
chequeo("3i el porcentaje redondea al centavo (33.33% de 15 = 5.00)", r["descuento_promos"] == 5.0, str(r["descuento_promos"]))

# ═════════════════════════════════════════════════════════════════════
print("\n4) Varias promociones a la vez")
r = m.calcular(carrito((22, 1), (32, 1), (12, 2)), [RON_COCA_HIELO, DOSXUNO], tienda())
chequeo("4a promos que no se tocan se aplican las dos (hielo gratis y 2x1)", total_unidades(r, 41) == 1 and r["subtotal"] == 120 + 12 + 15)

# Compiten por las mismas cocas: Ron+Coca→hielo (ahorra 15) y "Coca 2 por 20" (ahorra 4)
pack = promo(12, "2 cocas por 20", "combo", lleva=[(32, 2)], precio_combo=20.0)
r = m.calcular(carrito((22, 1), (32, 3)), [pack, RON_COCA_HIELO], tienda())
ids = [p["id"] for p in r["promos"]]
chequeo("4b gana la que más ahorra (hielo 15) y la otra usa las cocas que sobran", ids == [1, 12], str(ids))
chequeo("4c ninguna coca se usa en dos promos: 3 cocas en total", total_unidades(r, 32) == 3)
chequeo("4d total = 120 + 1 coca (12) + pack de 2 (20) = 152", r["subtotal"] == 152.0, str(r["subtotal"]))

# Empate de ahorro: gana la de mayor prioridad, luego la más antigua (id menor)
a = promo(20, "A", "descuento", lleva=[(12, 1)], descuento_modo="monto", descuento_valor=5)
b = promo(21, "B", "descuento", lleva=[(12, 1)], descuento_modo="monto", descuento_valor=5, prioridad=1)
r = m.calcular(carrito((12, 1)), [a, b], tienda())
chequeo("4e empate → gana la de mayor prioridad", [p["nombre"] for p in r["promos"]] == ["B"])
b["prioridad"] = 0
r = m.calcular(carrito((12, 1)), [b, a], tienda())
chequeo("4f empate y misma prioridad → la más antigua", [p["nombre"] for p in r["promos"]] == ["A"])

# ═════════════════════════════════════════════════════════════════════
print("\n5) Precio cambiado a mano")
r = m.calcular([{"nivel_id": 22, "cantidad": 1, "precio_unitario": 100.0}, {"nivel_id": 32, "cantidad": 1}], [RON_COCA_HIELO], tienda())
chequeo("5a si el ron tiene precio manual, no entra a la promo (no hay regalo)", total_unidades(r, 41) == 0 and r["subtotal"] == 112.0)
r = m.calcular([{"nivel_id": 22, "cantidad": 1, "precio_unitario": 120.0}, {"nivel_id": 32, "cantidad": 1, "precio_unitario": 12}], [RON_COCA_HIELO], tienda())
chequeo("5b escribir el mismo precio de lista NO cuenta como manual", total_unidades(r, 41) == 1)
r = m.calcular([{"nivel_id": 12, "cantidad": 2}, {"nivel_id": 12, "cantidad": 2, "precio_unitario": 10.0}], [DOSXUNO], tienda())
chequeo("5c misma cerveza a dos precios: 2 a lista entran a la promo, las 2 de precio manual no", r["promos"][0]["veces"] == 1 and r["subtotal"] == 15.0 + 20.0, str(r["subtotal"]))

# ═════════════════════════════════════════════════════════════════════
print("\n6) Vigencia (fechas, días y horario)")
BO = timezone(timedelta(hours=-4))
def cuando(y, mth, d, h, mi=0):
    return datetime(y, mth, d, h, mi, tzinfo=BO)
vie_noche = promo(30, "Viernes y sábado de noche", "regalo", lleva=[(22, 1)], regalo=[(41, 1)],
                  dias_semana=[5, 6], hora_inicio="20:00", hora_fin="02:00")
V = m.esta_vigente
chequeo("6a viernes 21:00 → vigente (2026-12-18 es viernes)", V(vie_noche, cuando(2026, 12, 18, 21)))
chequeo("6b viernes 19:59 → todavía no", not V(vie_noche, cuando(2026, 12, 18, 19, 59)))
chequeo("6c sábado 01:00 → sigue la del viernes (cruza la medianoche)", V(vie_noche, cuando(2026, 12, 19, 1)))
chequeo("6d sábado 02:00 → ya terminó", not V(vie_noche, cuando(2026, 12, 19, 2)))
chequeo("6e sábado 23:00 → vigente (sábado está incluido)", V(vie_noche, cuando(2026, 12, 19, 23)))
chequeo("6f domingo 01:00 → vigente (viene del sábado)", V(vie_noche, cuando(2026, 12, 20, 1)))
chequeo("6g domingo 21:00 → no (el domingo no está en la lista)", not V(vie_noche, cuando(2026, 12, 20, 21)))
chequeo("6h jueves 01:00 → no (viene del miércoles)", not V(vie_noche, cuando(2026, 12, 17, 1)))
fechas = promo(31, "Fiestas", "regalo", lleva=[(22, 1)], regalo=[(41, 1)], fecha_inicio="2026-12-20", fecha_fin="2026-12-31")
chequeo("6i fechas: el primer día entra, el último también y el siguiente no",
        V(fechas, cuando(2026, 12, 20, 0, 0)) and V(fechas, cuando(2026, 12, 31, 23, 59)) and not V(fechas, cuando(2027, 1, 1, 0, 0)) and not V(fechas, cuando(2026, 12, 19, 23, 59)))
chequeo("6j una promo pausada nunca está vigente", not V({**fechas, "activa": False}, cuando(2026, 12, 25, 12)))
chequeo("6k sin restricciones siempre vigente", V(promo(32, "x", "regalo", lleva=[(22, 1)], regalo=[(41, 1)]), cuando(2026, 12, 17, 3)))
chequeo("6l estados para el admin", m.estado_promo(fechas, cuando(2026, 12, 17, 12)) == "programada" and m.estado_promo(fechas, cuando(2027, 2, 1, 12)) == "vencida"
        and m.estado_promo(vie_noche, cuando(2026, 12, 17, 12)) == "fuera_de_horario" and m.estado_promo({**fechas, "activa": False}, cuando(2026, 12, 25, 12)) == "pausada"
        and m.estado_promo(fechas, cuando(2026, 12, 25, 12)) == "vigente")
chequeo("6m horas de tipo 'HH:MM:SS' (como las devuelve la base) funcionan", V({**vie_noche, "hora_inicio": "20:00:00", "hora_fin": "02:00:00"}, cuando(2026, 12, 18, 21)))

# ═════════════════════════════════════════════════════════════════════
print("\n7) Textos para el admin")
niv = tienda()
chequeo("7a regla de regalo", m.texto_regla(RON_COCA_HIELO, niv) == "Si lleva 1 Ron Abuelo Añejo 750ml (unidad) + 1 Coca-Cola 2L (unidad) → recibe gratis 1 Hielo en bolsa 5kg (bolsa)", m.texto_regla(RON_COCA_HIELO, niv))
chequeo("7b regla de combo", m.texto_regla(COMBO, niv).endswith("por Bs. 95.00"))
chequeo("7c 2x1 se lee 'Lleva 2, paga 1'", m.texto_regla(DOSXUNO, niv) == "Lleva 2 Cerveza Paceña 620ml (unidad), paga 1", m.texto_regla(DOSXUNO, niv))
chequeo("7d porcentaje", "10% de descuento" in m.texto_regla(DIEZ, niv))
chequeo("7e vigencia", m.texto_vigencia(vie_noche) == "Vie, Sáb · 20:00–02:00" and m.texto_vigencia(fechas) == "Del 20/12/2026 al 31/12/2026" and m.texto_vigencia(RON_COCA_HIELO) == "Siempre", m.texto_vigencia(vie_noche))
chequeo("7f días seguidos se resumen", m.texto_vigencia(promo(33, "x", "regalo", lleva=[(22, 1)], regalo=[(41, 1)], dias_semana=[1, 2, 3, 4, 5])) == "Lun a Vie")
al = m.alertas_de_configuracion(promo(34, "Pierde", "combo", lleva=[(51, 1)], precio_combo=50.0), niv)
chequeo("7g avisa si el combo se vende bajo el costo (60)", any("por debajo del costo" in a for a in al), str(al))
al = m.alertas_de_configuracion(promo(35, "Sin ahorro", "combo", lleva=[(51, 1)], precio_combo=90.0), niv)
chequeo("7h avisa si el combo no ahorra nada", any("no da ningún ahorro" in a for a in al), str(al))
chequeo("7i una promo de regalo bien armada no tiene alertas, solo una nota con lo que cuesta regalar",
        m.alertas_de_configuracion(RON_COCA_HIELO, niv) == [] and m.nota_de_costo(RON_COCA_HIELO, niv) == "Cada vez que se regala te cuesta Bs. 9.00.",
        str(m.nota_de_costo(RON_COCA_HIELO, niv)))
chequeo("7j los combos y descuentos no llevan nota de costo", m.nota_de_costo(promo(36, "C", "combo", lleva=[(51, 1)], precio_combo=80.0), niv) is None)

# ═════════════════════════════════════════════════════════════════════
print("\n8) Dinero exacto y reglas con miles de carritos al azar")
rnd = random.Random(2026)


def promos_al_azar(ids_niveles, cuantas):
    res = []
    for k in range(cuantas):
        tipo = rnd.choice(["regalo", "combo", "descuento"])
        lleva = [(n, rnd.randint(1, 3)) for n in rnd.sample(ids_niveles, rnd.randint(1, min(3, len(ids_niveles))))]
        p = {"id": k + 1, "nombre": f"P{k + 1}", "tipo": tipo, "activa": True, "prioridad": rnd.randint(0, 2),
             "limite_por_venta": rnd.choice([None, None, 1, 2]),
             "items": [{"rol": "lleva", "nivel_id": n, "cantidad": c} for n, c in lleva]}
        if tipo == "regalo":
            p["items"] += [{"rol": "regalo", "nivel_id": n, "cantidad": rnd.randint(1, 2)} for n in rnd.sample(ids_niveles, rnd.randint(1, 2))]
        elif tipo == "combo":
            p["precio_combo"] = round(rnd.uniform(1, 300), 2)
        else:
            modo = rnd.choice(["porcentaje", "monto", "gratis"])
            p["descuento_modo"] = modo
            total = sum(c for _, c in lleva)
            p["descuento_valor"] = {"porcentaje": round(rnd.uniform(1, 100), 2), "monto": round(rnd.uniform(0.5, 200), 2),
                                    "gratis": rnd.randint(1, max(1, total))}[modo]
        res.append(p)
    return res


fallas, corridas = [], 6000
for corrida in range(corridas):
    niv = tienda()
    for i in niv.values():
        i["stock"] = rnd.randint(0, 12)
    ids = list(niv)
    promos = promos_al_azar(ids, rnd.randint(0, 6))
    cart = [{"nivel_id": n, "cantidad": rnd.randint(1, 8), **({"precio_unitario": round(niv[n]["precio_venta"] * rnd.choice([0.5, 1.2]), 2)} if rnd.random() < 0.15 else {})}
            for n in rnd.sample(ids, rnd.randint(1, len(ids)))]
    for extra in range(rnd.randint(0, 2)):          # a veces la misma línea escaneada dos veces
        if cart:
            cart.append(dict(rnd.choice(cart)))
    r = m.calcular(cart, promos, niv)
    problemas = []

    suma_lineas = sum(cents(l["subtotal"]) for l in r["lineas"])
    if suma_lineas != cents(r["subtotal"]):
        problemas.append("la suma de las líneas no es el subtotal")
    bruto = sum(l["cantidad"] * cents(l["precio_unitario"]) for l in r["lineas"] if not l["es_regalo"])
    desc_cart = sum(cents(l["descuento"]) for l in r["lineas"] if not l["es_regalo"])
    if bruto - desc_cart != cents(r["subtotal"]):
        problemas.append("bruto - descuentos no da el subtotal")
    if cents(r["descuento_promos"]) != desc_cart:
        problemas.append("descuento_promos no coincide con las líneas")
    for l in r["lineas"]:
        pu, q = cents(l["precio_unitario"]), l["cantidad"]
        if not (0 <= cents(l["subtotal"]) <= q * pu):
            problemas.append(f"subtotal fuera de rango en {l['nivel_id']}")
        if cents(l["descuento"]) < 0 or cents(l["descuento"]) > q * pu:
            problemas.append("descuento fuera de rango")
        if l["es_regalo"] and cents(l["subtotal"]) != 0:
            problemas.append("un regalo cuesta algo")
        if l["promocion_id"] is None and (l["descuento"] != 0 or l["es_regalo"]):
            problemas.append("línea sin promo con descuento")
    # las unidades pagadas (no regalo) son exactamente las del carrito
    for n in ids:
        pedido = sum(c["cantidad"] for c in cart if c["nivel_id"] == n)
        pagadas = sum(l["cantidad"] for l in r["lineas"] if l["nivel_id"] == n and not l["es_regalo"])
        if pedido != pagadas:
            problemas.append(f"las unidades del carrito cambiaron en {n}: {pedido} vs {pagadas}")
        regaladas = sum(l["cantidad"] for l in r["lineas"] if l["nivel_id"] == n and l["es_regalo"])
        if regaladas and pedido + regaladas > niv[n]["stock"]:
            problemas.append(f"se regaló de más en {n}: carrito {pedido} + regalo {regaladas} > stock {niv[n]['stock']}")
    # una unidad solo entra en una promo: lo que consume cada promo no supera lo que había
    for n in ids:
        en_promos = sum(l["cantidad"] for l in r["lineas"] if l["nivel_id"] == n and l["promocion_id"] is not None and not l["es_regalo"])
        a_lista = sum(c["cantidad"] for c in cart if c["nivel_id"] == n and cents(c.get("precio_unitario", niv[n]["precio_venta"])) == cents(niv[n]["precio_venta"]))
        if en_promos > a_lista:
            problemas.append(f"promos usan más unidades de las que hay a precio de lista en {n}")
    # el mismo resultado sin importar el orden de escaneo
    cart2 = cart[:]
    rnd.shuffle(cart2)
    r2 = m.calcular(cart2, promos, niv)
    if (r2["subtotal"], r2["descuento_promos"], r2["valor_regalos"]) != (r["subtotal"], r["descuento_promos"], r["valor_regalos"]):
        problemas.append("el orden del carrito cambió el resultado")
    # nunca cuesta más que sin promos
    sin = m.calcular(cart, [], niv)
    if cents(r["subtotal"]) > cents(sin["subtotal"]):
        problemas.append("con promos cuesta más que sin promos")
    if problemas:
        fallas.append((corrida, problemas[:3]))
        if len(fallas) >= 5:
            break
chequeo(f"8a {corridas} carritos al azar sin ninguna violación de reglas", not fallas, str(fallas[:2]))

# Determinismo: misma entrada, misma salida
rnd = random.Random(7)
niv = tienda()
promos = promos_al_azar(list(niv), 5)
cart = carrito((22, 2), (32, 3), (12, 7), (51, 2))
unas = [m.calcular(cart, promos, niv) for _ in range(5)]
chequeo("8b misma entrada → mismo resultado", all(u == unas[0] for u in unas))
chequeo("8c las líneas de entrada no se modifican", cart == carrito((22, 2), (32, 3), (12, 7), (51, 2)))

# ═════════════════════════════════════════════════════════════════════
print("\n9) Utilidades")
chequeo("9a centavos redondea medio centavo hacia arriba", m.centavos("0.005") == 1 and m.centavos(2.675) == 268 and m.centavos("1.004") == 100)
chequeo("9b repartir no pierde ni inventa centavos", all(sum(m.repartir(t, {1: a, 2: b, 3: c}).values()) == t
                                                       for t in (1, 7, 100, 999, 12345) for a, b, c in ((1, 1, 1), (7, 3, 90), (0, 5, 5), (1000, 1, 1))))
chequeo("9c repartir sin pesos no revienta", m.repartir(500, {}) == {} and m.repartir(500, {1: 0}) == {1: 0})
try:
    m.centavos("abc")
    chequeo("9d un monto inválido avisa", False)
except ValueError:
    chequeo("9d un monto inválido avisa", True)

# ═════════════════════════════════════════════════════════════════════
fallidas = [r for r in RESULTADOS if not r[1]]
print(f"\n{len(RESULTADOS) - len(fallidas)}/{len(RESULTADOS)} comprobaciones correctas")
if fallidas:
    print("FALLARON:")
    for nombre, _, detalle in fallidas:
        print("  -", nombre, detalle)
    sys.exit(1)
