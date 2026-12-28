<template>
  <div class="rounded-xl border border-gray-200 p-4 bg-gray-50/60">
    <div class="flex flex-wrap items-baseline justify-between gap-x-3 mb-1">
      <h4 class="font-bold text-gray-800">{{ titulo }}</h4>
      <span v-if="total > 0" class="text-xs text-gray-500">
        Precio normal: <strong class="text-gray-700">Bs. {{ total.toFixed(2) }}</strong>
      </span>
    </div>
    <p v-if="ayuda" class="text-xs text-gray-500 mb-3">{{ ayuda }}</p>

    <div v-if="modelValue.length === 0"
      class="text-sm text-gray-400 italic bg-white border border-dashed border-gray-300 rounded-lg p-3 mb-3 text-center">
      {{ vacio }}
    </div>

    <ul v-else class="space-y-2 mb-3">
      <li v-for="(it, i) in modelValue" :key="it.nivel_id"
        class="flex items-center gap-2 bg-white rounded-lg border p-2"
        :class="it.nombre ? 'border-gray-200' : 'border-red-300 bg-red-50'">
        <span class="text-xl shrink-0">{{ icono(it.nivel) }}</span>
        <div class="flex-1 min-w-0 leading-tight">
          <div v-if="it.nombre" class="font-bold text-sm truncate">{{ it.nombre }}</div>
          <div v-else class="font-bold text-sm text-red-600">⚠️ Producto eliminado: quítalo de la lista</div>
          <div v-if="it.nombre" class="text-xs text-gray-500">
            <span class="capitalize">{{ it.nivel }}</span> · Bs. {{ precio(it.precio_venta) }}
            <span :class="it.stock > 0 ? 'text-green-600' : 'text-red-500 font-bold'">
              · {{ it.stock > 0 ? `stock ${it.stock}` : 'sin stock' }}
            </span>
          </div>
        </div>
        <label class="flex items-center gap-1 text-xs text-gray-500 shrink-0">
          Cant.
          <input type="number" min="1" max="999" :value="it.cantidad"
            @input="cambiarCantidad(i, $event.target.value)"
            class="w-16 p-1 border border-gray-300 rounded text-center focus:outline-none focus:border-brand" />
        </label>
        <button type="button" @click="quitar(i)" title="Quitar"
          class="text-red-500 hover:text-red-700 bg-red-50 hover:bg-red-100 w-8 h-8 rounded shrink-0 transition-colors">✕</button>
      </li>
    </ul>

    <input v-model="busqueda" type="text" :placeholder="placeholder"
      class="w-full px-4 py-2 rounded-lg border border-gray-200 bg-white text-sm focus:outline-none focus:border-brand" />

    <div v-if="buscando" class="mt-2 text-xs text-gray-500">🔍 Buscando...</div>
    <div v-else-if="mensaje" class="mt-2 text-xs text-gray-500">{{ mensaje }}</div>

    <div v-if="resultados.length > 0"
      class="mt-2 border border-gray-200 rounded-xl overflow-hidden bg-white max-h-64 overflow-y-auto">
      <div v-for="prod in resultados" :key="prod.id" class="p-3 border-b border-gray-100 last:border-0">
        <div class="mb-1 text-sm">
          <span class="font-bold">{{ prod.nombre }}</span>
          <span class="text-xs text-gray-400 ml-2">{{ prod.codigo }}</span>
        </div>
        <div v-if="!prod.niveles || prod.niveles.length === 0" class="text-xs text-gray-400 italic">
          Este producto no tiene niveles de venta en Inventario.
        </div>
        <div v-else class="flex flex-wrap gap-2">
          <button v-for="nivel in prod.niveles" :key="nivel.id" type="button" @click="agregar(prod, nivel)"
            class="text-left bg-brand-tint hover:bg-brand hover:text-white border border-brand-line rounded-lg px-3 py-1.5 text-xs transition-colors">
            <span class="font-bold capitalize">{{ icono(nivel.nivel) }} {{ nivel.nivel }}</span>
            · Bs. {{ precio(nivel.precio_venta) }}
            <span class="opacity-75">· stock {{ nivel.stock }}</span>
            <span class="font-bold"> ＋</span>
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onBeforeUnmount } from 'vue'
import promocionesService from '@/services/promocionesService'

// Lista de productos (con su nivel de venta y cantidad) de una promoción, con buscador.
// v-model: [{ nivel_id, cantidad, nombre, codigo, nivel, precio_venta, precio_compra, stock }]
const props = defineProps({
  modelValue: { type: Array, default: () => [] },
  titulo: { type: String, required: true },
  ayuda: { type: String, default: '' },
  vacio: { type: String, default: 'Todavía no elegiste ningún producto.' },
  placeholder: { type: String, default: '🔍 Buscar producto por nombre o código y tocar el nivel que quieres...' },
})
const emit = defineEmits(['update:modelValue'])

const busqueda = ref('')
const resultados = ref([])
const buscando = ref(false)
const mensaje = ref('')

const ICONOS = { jaba: '🧃', caja: '📦', paquete: '🥡', bolsa: '🛍️', unidad: '🔹', botella: '🍾' }
const icono = (nivel) => ICONOS[nivel] || '📦'
const precio = (n) => Number(n || 0).toFixed(2)

const total = computed(() =>
  props.modelValue.reduce((acc, it) => acc + (Number(it.precio_venta) || 0) * (Number(it.cantidad) || 0), 0)
)

const quitar = (i) => emit('update:modelValue', props.modelValue.filter((_, k) => k !== i))

const cambiarCantidad = (i, valor) => {
  let n = Math.trunc(Number(valor))
  if (!Number.isFinite(n) || n < 1) n = 1
  if (n > 999) n = 999
  emit('update:modelValue', props.modelValue.map((it, k) => (k === i ? { ...it, cantidad: n } : it)))
}

const agregar = (prod, nivel) => {
  const existe = props.modelValue.findIndex((it) => it.nivel_id === nivel.id)
  if (existe !== -1) {
    cambiarCantidad(existe, (Number(props.modelValue[existe].cantidad) || 1) + 1)
  } else {
    emit('update:modelValue', [
      ...props.modelValue,
      {
        nivel_id: nivel.id, cantidad: 1, nombre: prod.nombre, codigo: prod.codigo, nivel: nivel.nivel,
        precio_venta: nivel.precio_venta, precio_compra: nivel.precio_compra, stock: nivel.stock,
      },
    ])
  }
  busqueda.value = ''
  resultados.value = []
  mensaje.value = ''
}

let temporizador = null
let secuencia = 0
watch(busqueda, (valor) => {
  clearTimeout(temporizador)
  const termino = (valor || '').trim()
  secuencia++
  if (termino.length < 2) {
    resultados.value = []
    mensaje.value = ''
    buscando.value = false
    return
  }
  const mia = secuencia
  buscando.value = true
  temporizador = setTimeout(async () => {
    try {
      // Un código de barras (solo números, largo) se busca por código; lo demás, por nombre
      const lista = /^\d{6,}$/.test(termino)
        ? await promocionesService.buscarPorCodigo(termino)
        : await promocionesService.buscarProductos(termino)
      if (mia !== secuencia) return
      resultados.value = lista
      mensaje.value = lista.length === 0 ? `No se encontró ningún producto con «${termino}»` : ''
    } catch {
      if (mia !== secuencia) return
      resultados.value = []
      mensaje.value = 'No se pudo buscar. Revisa tu conexión e inténtalo de nuevo.'
    } finally {
      if (mia === secuencia) buscando.value = false
    }
  }, 300)
})

onBeforeUnmount(() => clearTimeout(temporizador))
</script>
