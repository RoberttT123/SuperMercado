"""
A quién se le vendió: el nombre que se muestra en reportes, dashboard y notas de venta.

  1. El cliente registrado de la venta (ventas.cliente_id → clientes.nombre).
  2. Si la venta salió de un pedido que tomó un vendedor, el nombre que el vendedor escribió en el pedido
     (aunque esa persona no esté registrada como cliente).
  3. Si no hay ninguno, no hay nombre (el reporte muestra SIN_CLIENTE).
"""
from app.supabase_client import supabase

SIN_CLIENTE = "Sin cliente"
TROZO_DE_IDS = 150    # ids por consulta (con más, la dirección se vuelve demasiado larga)


def nombres_de_pedidos(venta_ids) -> dict:
    """{venta_id: nombre escrito en el pedido} para las ventas que salieron de un pedido."""
    ids = sorted({i for i in venta_ids if i is not None})
    nombres = {}
    for i in range(0, len(ids), TROZO_DE_IDS):
        trozo = ids[i:i + TROZO_DE_IDS]
        try:
            filas = supabase.table("pedidos").select("venta_id, cliente").in_("venta_id", trozo).execute().data or []
        except Exception as e:          # un reporte nunca debe caerse por no poder leer los nombres de los pedidos
            print(f"⚠️ No se pudieron leer los nombres de los pedidos: {e}")
            return nombres
        for f in filas:
            nombre = (f.get("cliente") or "").strip()
            if nombre and f.get("venta_id") is not None:
                nombres[f["venta_id"]] = nombre
    return nombres


def poner_nombres(ventas: list) -> list:
    """Agrega `cliente_nombre` a cada venta (None si no hay) y quita el campo auxiliar `clientes`.

    Las ventas vienen de una consulta con clientes(nombre) incluido."""
    sin_registrado = [v["id"] for v in ventas if not (v.get("clientes") or {}).get("nombre")]
    de_pedidos = nombres_de_pedidos(sin_registrado) if sin_registrado else {}
    for v in ventas:
        registrado = (v.get("clientes") or {}).get("nombre")
        v["cliente_nombre"] = registrado or de_pedidos.get(v["id"])
        v.pop("clientes", None)
    return ventas
