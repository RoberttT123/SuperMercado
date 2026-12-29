<template>
  <div class="p-4 md:p-8 md:pl-10 max-w-full">

    <!-- Encabezado -->
    <div class="mb-6 border-b border-brand-soft pb-4 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 class="text-3xl font-black text-brand mb-1">📋 Pedidos</h1>
        <p class="text-gray-500 text-sm">Lo que toman los vendedores en visita. Aquí ves qué productos se van a necesitar.</p>
      </div>
      <div class="flex items-center gap-3">
        <span v-if="horaActualizado" class="text-xs text-gray-400">Actualizado a las {{ horaActualizado }} · se refresca solo cada minuto</span>
        <button @click="recargar" :disabled="cargando"
          class="text-sm bg-gray-100 hover:bg-gray-200 text-gray-700 font-bold px-4 py-2 rounded-lg transition-colors disabled:opacity-50">
          🔄 Actualizar
        </button>
      </div>
    </div>

    <!-- Resumen -->
    <section class="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
      <div class="bg-white rounded-2xl p-5 border border-brand-soft shadow-sm">
        <div class="text-xs font-bold text-gray-400 uppercase mb-1">⏳ Pedidos esperando</div>
        <div class="text-3xl font-black text-brand" data-prueba="kpi-pedidos">{{ datos.resumen.pedidos }}</div>
        <div class="text-xs text-gray-400 mt-1">
          {{ vendedorElegido ? 'de ' + vendedorElegido : datos.vendedores.length + (datos.vendedores.length === 1 ? ' vendedor' : ' vendedores') }}
        </div>
      </div>

      <div class="bg-white rounded-2xl p-5 border border-brand-soft shadow-sm">
        <div class="text-xs font-bold text-gray-400 uppercase mb-1">💰 Valor de los pedidos</div>
        <div class="text-3xl font-black text-brand">Bs. {{ datos.resumen.total.toFixed(2) }}</div>
        <div class="text-xs text-gray-400 mt-1">a los precios del pedido</div>
      </div>

      <div class="bg-white rounded-2xl p-5 border border-brand-soft shadow-sm">
        <div class="text-xs font-bold text-gray-400 uppercase mb-1">📦 Productos a preparar</div>
        <div class="text-3xl font-black text-brand">{{ datos.resumen.productos }}</div>
        <div class="text-xs text-gray-400 mt-1">entre todos los pedidos</div>
      </div>

      <div class="bg-white rounded-2xl p-5 border shadow-sm"
        :class="datos.resumen.con_falta > 0 ? 'border-red-300 bg-red-50' : 'border-brand-soft'">
        <div class="text-xs font-bold uppercase mb-1" :class="datos.resumen.con_falta > 0 ? 'text-red-400' : 'text-gray-400'">
          ⚠️ No alcanza el stock
        </div>
        <div class="text-3xl font-black" :class="datos.resumen.con_falta > 0 ? 'text-red-600' : 'text-gray-400'" data-prueba="kpi-faltan">
          {{ datos.resumen.con_falta }}
        </div>
        <div class="text-xs mt-1" :class="datos.resumen.con_falta > 0 ? 'text-red-500' : 'text-gray-400'">
          {{ datos.resumen.con_falta > 0 ? 'productos por reponer' : 'todo alcanza ✅' }}
        </div>
      </div>
    </section>

    <!-- Pedidos que llegaron mientras se miraba esta pantalla -->
    <div v-if="nuevos.length" class="mb-4 p-4 bg-green-50 border border-green-200 rounded-xl flex items-start justify-between gap-3" data-prueba="aviso-nuevos">
      <div>
        <div class="font-bold text-green-800">🆕 {{ nuevos.length === 1 ? 'Llegó 1 pedido nuevo' : `Llegaron ${nuevos.length} pedidos nuevos` }}</div>
        <div class="text-sm text-green-700">{{ textoNuevos }}</div>
      </div>
      <button @click="nuevos = []" class="text-green-700 hover:text-green-900 font-bold text-sm px-2" title="Cerrar aviso">✕</button>
    </div>

    <!-- Filtro por vendedor (aplica a las tres pestañas) -->
    <div v-if="vendedoresParaElegir.length > 1 || vendedorElegido" class="flex flex-wrap items-center gap-2 mb-4">
      <span class="text-xs font-bold text-gray-400 uppercase mr-1">Vendedor:</span>
      <button @click="elegirVendedor('')" :class="chip(vendedorElegido === '')">Todos ({{ datos.resumen.pedidos_en_total }})</button>
      <button v-for="v in vendedoresParaElegir" :key="v.vendedor" @click="elegirVendedor(v.vendedor)"
        :class="chip(vendedorElegido === v.vendedor)">
        👤 {{ v.vendedor }} ({{ v.pedidos }})
      </button>
    </div>

    <!-- Pestañas -->
    <div class="mb-6 flex border-b border-gray-200 overflow-x-auto">
      <button @click="cambiarTab('productos')" data-prueba="tab-productos"
        :class="['whitespace-nowrap py-3 px-6 font-bold text-sm transition-colors relative', tab === 'productos' ? 'text-brand border-b-2 border-brand' : 'text-gray-500 hover:text-gray-700']">
        📦 Productos que se necesitan
        <span v-if="datos.resumen.con_falta > 0"
          class="absolute -top-1 -right-1 bg-red-500 text-white text-[10px] font-black w-5 h-5 rounded-full flex items-center justify-center"
          title="Productos que no alcanzan">{{ datos.resumen.con_falta }}</span>
      </button>
      <button @click="cambiarTab('pedidos')" data-prueba="tab-pedidos"
        :class="['whitespace-nowrap py-3 px-6 font-bold text-sm transition-colors relative', tab === 'pedidos' ? 'text-brand border-b-2 border-brand' : 'text-gray-500 hover:text-gray-700']">
        📋 Pedidos esperando
        <span v-if="datos.resumen.pedidos > 0"
          class="absolute -top-1 -right-1 bg-brand text-white text-[10px] font-black w-5 h-5 rounded-full flex items-center justify-center">{{ datos.resumen.pedidos }}</span>
      </button>
      <button @click="cambiarTab('historial')" data-prueba="tab-historial"
        :class="['whitespace-nowrap py-3 px-6 font-bold text-sm transition-colors', tab === 'historial' ? 'text-brand border-b-2 border-brand' : 'text-gray-500 hover:text-gray-700']">
        🗂️ Historial
      </button>
    </div>

    <div class="bg-white rounded-2xl p-6 border border-brand-soft shadow-sm mb-10">

      <div v-if="error" class="text-center py-8 bg-red-50 border border-red-200 rounded-xl text-red-600" data-prueba="error">
        <div class="font-bold mb-2">❌ {{ error }}</div>
        <button @click="recargar" class="text-sm bg-white border border-red-200 hover:bg-red-100 font-bold px-4 py-2 rounded-lg">Reintentar</button>
      </div>

      <div v-else-if="cargando" class="text-center py-10 text-gray-400">⏳ Cargando pedidos...</div>

      <!-- ══════════════ PRODUCTOS QUE SE NECESITAN ══════════════ -->
      <div v-else-if="tab === 'productos'">
        <div class="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div>
            <h2 class="text-lg font-bold text-brand">Productos que se van a necesitar</h2>
            <p class="text-xs text-gray-500">La suma de todos los pedidos que esperan entrega, comparada con el stock de ahora.</p>
          </div>
          <div class="flex flex-wrap items-center gap-3">
            <input v-model="busqueda" type="text" placeholder="🔍 Buscar producto..."
              class="px-4 py-2 rounded-lg border border-gray-200 focus:outline-none focus:border-brand text-sm w-56">
            <label class="flex items-center gap-2 text-sm font-bold text-gray-600 cursor-pointer select-none">
              <input v-model="soloFaltan" type="checkbox" class="accent-brand w-4 h-4"> Solo los que faltan
            </label>
          </div>
        </div>

        <div v-if="vendedorElegido && datos.productos.length > 0" class="mb-4 text-xs bg-blue-50 border border-blue-200 text-blue-700 rounded-lg px-3 py-2" data-prueba="nota-filtro">
          Estás viendo solo lo que pidió <b>{{ vendedorElegido }}</b>: el stock se compara únicamente con sus pedidos. Elige «Todos» para ver si alcanza para todos los vendedores juntos.
        </div>

        <div v-if="datos.productos.length === 0" class="text-center py-10 text-gray-400 bg-gray-50 rounded-xl border border-gray-200" data-prueba="vacio-productos">
          <div class="text-4xl mb-2">🎉</div>
          <div class="font-bold">No hay pedidos esperando entrega</div>
          <div class="text-xs mt-1">Cuando un vendedor tome un pedido va a aparecer aquí solo.</div>
        </div>
        <div v-else-if="productosFiltrados.length === 0" class="text-center py-8 text-gray-500 bg-gray-50 rounded-xl border border-gray-200">
          Ningún producto coincide con lo que buscas.
        </div>
        <div v-else class="overflow-x-auto">
          <table class="w-full text-left border-collapse" data-prueba="tabla-productos">
            <thead>
              <tr class="border-b-2 border-gray-100 text-sm text-gray-500">
                <th class="pb-2">Producto</th>
                <th class="pb-2">Presentación</th>
                <th class="pb-2 text-right">Piden</th>
                <th class="pb-2 text-right">En stock</th>
                <th class="pb-2 pl-6">Estado</th>
                <th class="pb-2 text-center">Pedidos</th>
                <th class="pb-2"></th>
              </tr>
            </thead>
            <tbody class="divide-y divide-gray-100">
              <template v-for="f in productosFiltrados" :key="claveProducto(f)">
                <tr class="cursor-pointer hover:bg-brand-tint/50" :class="f.estado === 'falta' ? 'bg-red-50/60' : ''"
                  @click="alternarProducto(claveProducto(f))" :data-prueba="'fila-' + (f.codigo || '') + '-' + (f.nivel || '')">
                  <td class="py-3 font-bold">
                    {{ f.producto }}
                    <span v-if="f.codigo" class="text-xs text-gray-400 font-normal ml-1">{{ f.codigo }}</span>
                  </td>
                  <td class="py-3 text-sm capitalize text-gray-600">{{ nivelIcono(f.nivel) }} {{ f.nivel || '—' }}</td>
                  <td class="py-3 text-right font-black text-lg">{{ f.cantidad }}</td>
                  <td class="py-3 text-right text-sm text-gray-600">{{ f.stock ?? '—' }}</td>
                  <td class="py-3 pl-6">
                    <span class="text-xs font-bold px-3 py-1 rounded-full whitespace-nowrap" :class="estilos[f.estado].clase">
                      {{ estilos[f.estado].texto(f) }}
                    </span>
                  </td>
                  <td class="py-3 text-center text-sm text-gray-500">{{ f.pedidos }}</td>
                  <td class="py-3 text-right text-gray-400">{{ productoAbierto === claveProducto(f) ? '▲' : '▼' }}</td>
                </tr>
                <tr v-if="productoAbierto === claveProducto(f)" class="bg-gray-50">
                  <td colspan="7" class="px-4 py-3">
                    <div class="text-xs font-bold text-gray-500 uppercase mb-2">Quién lo pidió</div>
                    <div class="flex flex-wrap gap-2">
                      <span v-for="(d, n) in f.detalle" :key="d.pedido_id + '-' + n"
                        class="bg-white border border-gray-200 rounded-lg px-3 py-1.5 text-sm">
                        <b>{{ d.cantidad }}</b> · {{ d.cliente }}
                        <span class="text-xs text-gray-400">({{ d.vendedor || 'sin vendedor' }} · {{ d.numero }})</span>
                      </span>
                    </div>
                  </td>
                </tr>
              </template>
            </tbody>
          </table>
        </div>
      </div>

      <!-- ══════════════ PEDIDOS (esperando / historial) ══════════════ -->
      <div v-else>
        <div class="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div>
            <h2 class="text-lg font-bold text-brand">
              {{ tab === 'pedidos' ? 'Pedidos esperando entrega' : 'Historial de pedidos de los vendedores' }}
            </h2>
            <p class="text-xs text-gray-500">
              {{ tab === 'pedidos'
                ? 'El vendedor los entrega y los cobra; aquí solo los ves para ir preparando.'
                : `Los últimos ${historial.limite} pedidos, de más nuevo a más viejo.` }}
            </p>
          </div>
          <div v-if="tab === 'historial'" class="flex flex-wrap items-center gap-2">
            <button v-for="e in estadosHistorial" :key="e.valor" @click="elegirEstado(e.valor)" :class="chip(estadoHistorial === e.valor)">{{ e.texto }}</button>
          </div>
        </div>

        <div v-if="listaMostrada.length === 0" class="text-center py-10 text-gray-400 bg-gray-50 rounded-xl border border-gray-200" data-prueba="vacio-pedidos">
          <div class="text-4xl mb-2">{{ tab === 'pedidos' ? '🎉' : '🗂️' }}</div>
          <div class="font-bold">{{ tab === 'pedidos' ? 'No hay pedidos esperando entrega' : 'No hay pedidos con ese filtro' }}</div>
        </div>

        <div v-else class="space-y-4" data-prueba="lista-pedidos">
          <div v-for="p in listaMostrada" :key="p.id" class="border border-gray-200 rounded-xl overflow-hidden" :data-prueba="'pedido-' + p.numero">
            <div class="flex items-center justify-between gap-3 p-4 bg-gray-50 cursor-pointer" @click="alternarPedido(p.id)">
              <div class="min-w-0">
                <div class="flex flex-wrap items-center gap-2">
                  <span class="font-black text-brand">{{ p.numero }}</span>
                  <span v-if="esNuevo(p.id)" class="text-[10px] bg-green-100 text-green-700 px-1.5 py-0.5 rounded-full font-bold">NUEVO</span>
                  <span v-if="p.cliente_registrado" class="text-[10px] bg-blue-100 text-blue-600 px-1.5 py-0.5 rounded-full font-bold">CLIENTE REGISTRADO</span>
                </div>
                <div class="text-sm font-bold text-gray-700">{{ p.cliente }}</div>
                <div class="text-xs text-gray-400">
                  👤 {{ p.vendedor || 'sin vendedor' }} · {{ formatoFecha(p.fecha) }}
                  <span v-if="p.estado === 'pendiente'" :class="diasEspera(p.fecha) >= 2 ? 'text-orange-500 font-bold' : ''">· {{ haceCuanto(p.fecha) }}</span>
                  <span v-if="p.notas"> · 📝 {{ p.notas }}</span>
                </div>
              </div>
              <div class="flex items-center gap-3 shrink-0">
                <div class="text-right">
                  <div class="font-black">Bs. {{ p.total.toFixed(2) }}</div>
                  <div class="text-xs text-gray-400">{{ p.items.length }} {{ p.items.length === 1 ? 'producto' : 'productos' }}</div>
                </div>
                <span class="text-xs font-bold px-3 py-1 rounded-full whitespace-nowrap hidden sm:inline-block"
                  :class="estadoPedido[p.estado]?.clase || 'bg-gray-100 text-gray-500'">
                  {{ estadoPedido[p.estado]?.texto || p.estado }}
                </span>
                <span class="text-gray-400">{{ pedidoAbierto === p.id ? '▲' : '▼' }}</span>
              </div>
            </div>

            <div v-if="pedidoAbierto === p.id" class="p-4 border-t border-gray-100">
              <div v-if="p.venta" class="mb-3 text-sm bg-green-50 border border-green-200 text-green-800 rounded-lg px-3 py-2">
                🧾 Entregado: venta {{ p.venta.numero_venta }} · Bs. {{ Number(p.venta.total).toFixed(2) }}
                <span v-if="p.venta.metodo_pago" class="capitalize"> · {{ p.venta.metodo_pago }}</span>
              </div>
              <div v-if="p.items.length === 0" class="text-sm text-gray-400 italic">Este pedido no tiene productos.</div>
              <div v-else class="overflow-x-auto">
                <table class="w-full text-left border-collapse">
                  <thead>
                    <tr class="border-b border-gray-100 text-xs text-gray-500 uppercase">
                      <th class="pb-2">Producto</th>
                      <th class="pb-2">Presentación</th>
                      <th class="pb-2 text-right">Cant.</th>
                      <th class="pb-2 text-right">Precio</th>
                      <th class="pb-2 text-right">Subtotal</th>
                      <th v-if="p.estado === 'pendiente'" class="pb-2 text-right">Stock ahora</th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-gray-50">
                    <tr v-for="(i, n) in p.items" :key="n">
                      <td class="py-2 text-sm font-bold">{{ i.producto }}</td>
                      <td class="py-2 text-sm capitalize text-gray-600">{{ i.nivel || '—' }}</td>
                      <td class="py-2 text-sm text-right font-bold">{{ i.cantidad }}</td>
                      <td class="py-2 text-sm text-right">Bs. {{ i.precio_venta.toFixed(2) }}</td>
                      <td class="py-2 text-sm text-right font-bold">Bs. {{ i.subtotal.toFixed(2) }}</td>
                      <td v-if="p.estado === 'pendiente'" class="py-2 text-sm text-right"
                        :class="i.stock != null && (i.stock < i.cantidad || faltaDe[i.nivel_id]) ? 'text-red-600 font-bold' : 'text-gray-500'">
                        {{ i.stock ?? '—' }}<span v-if="i.stock != null && i.stock < i.cantidad"> ⚠️</span>
                        <span v-if="faltaDe[i.nivel_id]" class="block text-[10px] font-bold">⚠️ en total faltan {{ faltaDe[i.nivel_id] }}</span>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <div class="flex justify-end mt-3">
                <button @click.stop="pedidosVendedoresService.descargarHoja(p)"
                  class="text-sm bg-white border border-gray-200 hover:bg-gray-100 text-gray-700 font-bold px-4 py-2 rounded-xl transition-colors">
                  📄 Hoja del pedido (PDF)
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>

    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import pedidosVendedoresService from '@/services/pedidosVendedoresService'
import { usePedidosVendedoresStore } from '@/stores/pedidosVendedoresStore'
import { aFecha, formatoFechaHora, ZONA_BOLIVIA } from '@/lib/fechas'
import { vigilarActividad, anotarActividad, hayActividadReciente } from '@/lib/actividad'

const store = usePedidosVendedoresStore()

const tab = ref('productos')            // productos | pedidos | historial
const cargando = ref(true)
const error = ref('')
const actualizado = ref(null)
const vendedorElegido = ref('')         // '' = todos los vendedores

const datos = ref({
  resumen: { pedidos: 0, pedidos_en_total: 0, productos: 0, con_falta: 0, total: 0 },
  vendedores: [], productos: [], pedidos: [],
})
const historial = ref({ pedidos: [], limite: 100 })
const estadoHistorial = ref('todos')

const busqueda = ref('')
const soloFaltan = ref(false)
const productoAbierto = ref(null)
const pedidoAbierto = ref(null)

const nivelIcono = (nivel) => ({
  jaba: '🧃', caja: '📦', paquete: '🥡', bolsa: '🛍️', unidad: '🔹',
}[nivel] || '📦')

// ── Colores y textos ─────────────────────────────────────────────────
const estilos = {
  falta: { clase: 'bg-red-100 text-red-600', texto: (f) => `⚠️ Faltan ${f.falta}` },
  justo: { clase: 'bg-yellow-100 text-yellow-700', texto: (f) => `Alcanza justo · quedan ${f.queda}` },
  ok: { clase: 'bg-green-100 text-green-700', texto: (f) => `✅ Alcanza · quedan ${f.queda}` },
  sin_dato: { clase: 'bg-gray-100 text-gray-500', texto: () => 'Sin dato de stock' },
}
const estadoPedido = {
  pendiente: { clase: 'bg-yellow-100 text-yellow-700', texto: '⏳ Esperando' },
  entregado: { clase: 'bg-green-100 text-green-700', texto: '✅ Entregado' },
  cancelado: { clase: 'bg-red-100 text-red-500', texto: '❌ Cancelado' },
}
const estadosHistorial = [
  { valor: 'todos', texto: '📋 Todos' },
  { valor: 'entregado', texto: '✅ Entregados' },
  { valor: 'cancelado', texto: '❌ Cancelados' },
]
const chip = (activo) => [
  'px-3 py-1.5 rounded-full text-xs font-bold transition-colors',
  activo ? 'bg-brand text-white' : 'bg-gray-100 text-gray-600 hover:bg-gray-200',
]

// ── Fechas ───────────────────────────────────────────────────────────
const formatoFecha = (f) => formatoFechaHora(f)
const horaActualizado = computed(() =>
  actualizado.value
    ? actualizado.value.toLocaleTimeString('es-BO', { timeZone: ZONA_BOLIVIA, hour: '2-digit', minute: '2-digit' })
    : ''
)
const diasEspera = (f) => {
  const d = aFecha(f)
  return d ? (Date.now() - d.getTime()) / 86400000 : 0
}
const haceCuanto = (f) => {
  const d = aFecha(f)
  if (!d) return ''
  const min = Math.round((Date.now() - d.getTime()) / 60000)
  if (min < 1) return 'recién llegó'
  if (min < 60) return `hace ${min} min`
  const horas = Math.floor(min / 60)
  if (horas < 24) return `hace ${horas} h`
  const dias = Math.floor(horas / 24)
  return `hace ${dias} ${dias === 1 ? 'día' : 'días'}`
}

// ── Lo que se muestra ────────────────────────────────────────────────
const vendedoresParaElegir = computed(() => datos.value.vendedores.filter((v) => v.vendedor))

const claveProducto = (f) => (f.nivel_id != null ? `n${f.nivel_id}` : `p${f.producto_id}-${f.producto}`)

const productosFiltrados = computed(() => {
  const texto = busqueda.value.trim().toLowerCase()
  return datos.value.productos.filter((f) => {
    if (soloFaltan.value && f.estado !== 'falta') return false
    if (!texto) return true
    return f.producto.toLowerCase().includes(texto) || (f.codigo || '').toLowerCase().includes(texto)
  })
})

const listaMostrada = computed(() => (tab.value === 'pedidos' ? datos.value.pedidos : historial.value.pedidos))

// Productos que no alcanzan sumando todos los pedidos (para marcarlos también dentro de cada pedido)
const faltaDe = computed(() => {
  const m = {}
  for (const f of datos.value.productos) if (f.nivel_id != null && f.estado === 'falta') m[f.nivel_id] = f.falta
  return m
})

const alternarProducto = (clave) => { productoAbierto.value = productoAbierto.value === clave ? null : clave }
const alternarPedido = (id) => { pedidoAbierto.value = pedidoAbierto.value === id ? null : id }

// ── Carga ────────────────────────────────────────────────────────────
// Pedidos que llegaron desde la última vez que se miró (solo se avisa en los refrescos automáticos)
let vistos = null
const nuevos = ref([])
const esNuevo = (id) => nuevos.value.some((n) => n.id === id)
const textoNuevos = computed(() => {
  const nombres = nuevos.value.slice(0, 3).map((n) => `${n.cliente}${n.vendedor ? ' (' + n.vendedor + ')' : ''}`)
  const mas = nuevos.value.length - nombres.length
  return nombres.join(', ') + (mas > 0 ? ` y ${mas} más` : '')
})

const cargarPendientes = async ({ silencioso = false } = {}) => {
  if (!silencioso) cargando.value = true
  try {
    const r = await pedidosVendedoresService.getPendientes(vendedorElegido.value || null)
    if (silencioso && vistos) {
      const llegaron = r.pedidos.filter((p) => !vistos.has(p.id))
      if (llegaron.length) {
        nuevos.value = [...nuevos.value, ...llegaron.map((p) => ({ id: p.id, cliente: p.cliente, vendedor: p.vendedor }))]
      }
    }
    vistos = new Set(r.pedidos.map((p) => p.id))
    datos.value = r
    store.fijarConteo(r.resumen.pedidos_en_total)
    actualizado.value = new Date()
    error.value = ''
  } catch (e) {
    if (!silencioso) error.value = e.response?.data?.detail || 'No se pudieron cargar los pedidos. Revisa tu conexión e inténtalo de nuevo.'
  } finally {
    if (!silencioso) cargando.value = false
  }
}

const cargarHistorial = async () => {
  cargando.value = true
  try {
    historial.value = await pedidosVendedoresService.getHistorial(estadoHistorial.value, vendedorElegido.value || null)
    error.value = ''
  } catch (e) {
    error.value = e.response?.data?.detail || 'No se pudo cargar el historial. Inténtalo de nuevo.'
  } finally {
    cargando.value = false
  }
}

const recargar = async () => {
  nuevos.value = []
  vistos = null
  if (tab.value === 'historial') await cargarHistorial()
  else await cargarPendientes()
}

const cambiarTab = async (nuevaTab) => {
  tab.value = nuevaTab
  pedidoAbierto.value = null
  if (nuevaTab === 'historial') await cargarHistorial()
  else if (error.value) await cargarPendientes()
}

const elegirVendedor = async (vendedor) => {
  vendedorElegido.value = vendedor
  nuevos.value = []
  vistos = null
  pedidoAbierto.value = null
  productoAbierto.value = null
  await cargarPendientes()
  if (tab.value === 'historial') await cargarHistorial()
}

const elegirEstado = async (estado) => {
  estadoHistorial.value = estado
  pedidoAbierto.value = null
  await cargarHistorial()
}

// Se refresca solo cada minuto mientras la pantalla está abierta y visible, y alguien la está usando
// (si nadie toca nada por 30 minutos se pausa, para no mantener viva una sesión abandonada).
let reloj = null
const refrescoAutomatico = () => {
  if (document.hidden || cargando.value || !hayActividadReciente()) return
  cargarPendientes({ silencioso: true })
}

// Al volver a esta pestaña se actualiza al instante (volver ya cuenta como actividad)
const alVolverALaPestana = () => {
  if (!document.hidden) anotarActividad()
  refrescoAutomatico()
}

onMounted(async () => {
  vigilarActividad()
  await cargarPendientes()
  reloj = setInterval(refrescoAutomatico, 60_000)
  document.addEventListener('visibilitychange', alVolverALaPestana)
})
onBeforeUnmount(() => {
  clearInterval(reloj)
  document.removeEventListener('visibilitychange', alVolverALaPestana)
})
</script>
