<template>
  <div class="p-4 md:p-8 md:pl-10 max-w-full">
    <div class="mb-6 flex flex-wrap justify-between items-end gap-3 border-b border-brand-soft pb-4">
      <div>
        <h1 class="text-3xl font-black text-brand mb-1">🎁 Promociones y combos</h1>
        <p class="text-gray-500 text-sm">
          Reglas como «si lleva un ron y una coca, le regalas hielo». El sistema las aplica solo al cobrar.
        </p>
      </div>
      <button v-if="instalado" @click="abrirNueva()"
        class="bg-brand hover:bg-brand-dark text-white font-bold py-2 px-6 rounded-lg transition-colors">
        ➕ Nueva promoción
      </button>
    </div>

    <!-- Aviso flotante -->
    <div v-if="aviso" role="status"
      class="fixed bottom-6 right-6 z-[60] bg-green-600 text-white font-bold px-5 py-3 rounded-xl shadow-lg">
      {{ aviso }}
    </div>

    <div v-if="error" class="bg-red-50 border border-red-200 text-red-700 rounded-xl p-4 mb-6 text-sm font-medium">
      {{ error }}
    </div>

    <div v-if="cargando" class="text-center py-16 text-gray-400">🔄 Cargando promociones...</div>

    <!-- Falta ejecutar el SQL -->
    <div v-else-if="!instalado && !error"
      class="bg-amber-50 border border-amber-300 text-amber-900 rounded-2xl p-6 max-w-3xl">
      <h2 class="font-black text-lg mb-2">⚠️ Las promociones todavía no están instaladas en la base de datos</h2>
      <p class="text-sm mb-3">
        Falta un paso que se hace una sola vez: abrir <strong>Supabase → SQL Editor</strong> del proyecto de
        BoloMarket, pegar el contenido del archivo <code class="bg-amber-100 px-1 rounded">backend-pdf/sql/promociones.sql</code>
        y tocar <strong>Run</strong>. Después vuelve a esta pantalla y toca el botón.
      </p>
      <button @click="cargar" class="bg-amber-500 hover:bg-amber-600 text-white font-bold py-2 px-5 rounded-lg">
        🔄 Ya lo ejecuté, volver a revisar
      </button>
    </div>

    <template v-else-if="instalado">
      <!-- Filtros -->
      <div v-if="promos.length > 0" class="flex flex-wrap items-center gap-2 mb-5">
        <button v-for="f in FILTROS" :key="f.id" @click="filtro = f.id"
          :class="['px-4 py-1.5 rounded-full text-sm font-bold border transition-colors',
            filtro === f.id ? 'bg-brand text-white border-brand' : 'bg-white text-gray-600 border-gray-200 hover:bg-brand-tint']">
          {{ f.texto }} <span class="opacity-70">({{ contar(f.id) }})</span>
        </button>
        <button @click="cargar" class="ml-auto text-sm font-bold text-gray-500 hover:text-brand">🔄 Actualizar</button>
      </div>

      <!-- Todavía no hay ninguna -->
      <div v-if="promos.length === 0"
        class="bg-white rounded-2xl p-8 shadow-sm border border-brand-soft max-w-4xl">
        <div class="text-5xl mb-3">🎁</div>
        <h2 class="text-xl font-black text-ink mb-1">Todavía no tienes promociones</h2>
        <p class="text-gray-500 text-sm mb-6">Empieza con uno de estos tipos; luego eliges los productos y listo.</p>
        <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
          <button v-for="(t, id) in TIPOS" :key="id" @click="abrirNueva(id)"
            class="text-left bg-brand-tint hover:bg-brand-wash border border-brand-line rounded-xl p-4 transition-colors">
            <div class="text-3xl mb-2">{{ t.icono }}</div>
            <div class="font-black text-ink">{{ t.nombre }}</div>
            <div class="text-xs text-gray-600 mt-1">{{ t.ejemplo }}</div>
          </button>
        </div>
      </div>

      <div v-else-if="visibles.length === 0" class="text-center py-12 text-gray-400">
        No hay promociones en este grupo.
      </div>

      <!-- Tarjetas -->
      <div v-else class="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <article v-for="p in visibles" :key="p.id"
          class="bg-white rounded-2xl p-5 shadow-sm border border-brand-soft flex flex-col gap-3"
          :class="{ 'opacity-70': p.estado === 'pausada' || p.estado === 'vencida' }">
          <div class="flex flex-wrap items-start justify-between gap-2">
            <div class="min-w-0">
              <div class="flex flex-wrap items-center gap-2 mb-1">
                <span :class="['text-xs font-bold px-2 py-0.5 rounded-full border', TIPOS[p.tipo].clase]">
                  {{ TIPOS[p.tipo].icono }} {{ TIPOS[p.tipo].nombre }}
                </span>
                <span :class="['text-xs font-bold px-2 py-0.5 rounded-full border', (ESTADOS[p.estado] || ESTADOS.vigente).clase]">
                  {{ (ESTADOS[p.estado] || ESTADOS.vigente).texto }}
                </span>
              </div>
              <h3 class="text-lg font-black text-ink leading-tight">{{ p.nombre }}</h3>
              <p v-if="p.descripcion" class="text-sm text-gray-500">{{ p.descripcion }}</p>
            </div>
          </div>

          <div class="bg-brand-tint border border-brand-line rounded-xl px-4 py-3 font-bold text-brand-dark">
            {{ p.regla }}
          </div>

          <div class="flex flex-wrap gap-x-4 gap-y-1 text-xs text-gray-500">
            <span>📅 {{ p.vigencia }}</span>
            <span v-if="p.limite_por_venta">🔢 Máximo {{ p.limite_por_venta }} por venta</span>
            <span v-if="p.prioridad">⭐ Prioridad {{ p.prioridad }}</span>
          </div>

          <p v-if="p.nota" class="text-xs text-gray-500">💡 {{ p.nota }}</p>
          <div v-for="(a, i) in p.alertas" :key="i"
            class="text-xs font-bold text-amber-800 bg-amber-50 border border-amber-200 rounded-lg px-3 py-2">
            ⚠️ {{ a }}
          </div>

          <div class="flex flex-wrap items-center gap-2 mt-auto pt-2 border-t border-gray-100">
            <button @click="pausarOActivar(p)" :disabled="ocupado === p.id"
              :class="['text-sm font-bold py-1.5 px-4 rounded-lg border transition-colors disabled:opacity-50',
                p.activa ? 'bg-white text-gray-600 border-gray-200 hover:bg-gray-50' : 'bg-brand text-white border-brand hover:bg-brand-dark']">
              {{ p.activa ? '⏸ Pausar' : '▶ Activar' }}
            </button>
            <button @click="abrirEditar(p)"
              class="text-sm font-bold py-1.5 px-4 rounded-lg border border-gray-200 bg-white text-gray-600 hover:bg-gray-50">
              ✏️ Editar
            </button>
            <button @click="borrar(p)" :disabled="ocupado === p.id"
              class="ml-auto text-sm font-bold py-1.5 px-3 rounded-lg text-red-600 bg-red-50 hover:bg-red-100 disabled:opacity-50">
              🗑️ Eliminar
            </button>
          </div>
        </article>
      </div>
    </template>

    <!-- ═══════════ Formulario ═══════════ -->
    <div v-if="mostrarForm" class="fixed inset-0 z-50 flex items-stretch md:items-center justify-center bg-black/50 md:p-6">
      <div class="bg-white w-full md:max-w-3xl md:rounded-2xl shadow-2xl flex flex-col max-h-screen md:max-h-[92vh]"
        role="dialog" aria-modal="true" aria-label="Formulario de promoción">

        <header class="px-6 py-4 border-b border-brand-soft flex items-center justify-between gap-3">
          <h2 class="text-xl font-black text-ink">
            {{ form.id ? '✏️ Editar promoción' : '➕ Nueva promoción' }}
          </h2>
          <button @click="cerrarForm" class="text-gray-400 hover:text-gray-700 text-2xl leading-none" title="Cerrar">✕</button>
        </header>

        <div class="px-6 py-5 overflow-y-auto flex flex-col gap-5">

          <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label class="block text-sm font-bold text-gray-700 mb-1" for="promo-nombre">Nombre de la promoción</label>
              <input id="promo-nombre" v-model="form.nombre" type="text" maxlength="80"
                placeholder="Ej.: Ron + Coca = Hielo gratis"
                class="w-full px-4 py-2 rounded-lg border border-gray-200 focus:outline-none focus:border-brand" />
            </div>
            <div>
              <label class="block text-sm font-bold text-gray-700 mb-1" for="promo-desc">Descripción (opcional)</label>
              <input id="promo-desc" v-model="form.descripcion" type="text" maxlength="200"
                placeholder="Solo para recordarla tú"
                class="w-full px-4 py-2 rounded-lg border border-gray-200 focus:outline-none focus:border-brand" />
            </div>
          </div>

          <!-- Tipo -->
          <div>
            <div class="block text-sm font-bold text-gray-700 mb-2">¿Qué tipo de promoción es?</div>
            <div class="grid grid-cols-1 md:grid-cols-3 gap-3">
              <button v-for="(t, id) in TIPOS" :key="id" type="button" @click="form.tipo = id"
                :aria-pressed="form.tipo === id"
                :class="['text-left rounded-xl border-2 p-3 transition-colors',
                  form.tipo === id ? 'border-brand bg-brand-tint' : 'border-gray-200 bg-white hover:bg-gray-50']">
                <div class="text-2xl">{{ t.icono }}</div>
                <div class="font-black text-sm text-ink">{{ t.nombre }}</div>
                <div class="text-xs text-gray-500 mt-0.5">{{ t.ejemplo }}</div>
              </button>
            </div>
          </div>

          <PromoProductos v-model="form.lleva"
            :titulo="form.tipo === 'combo' ? '📦 Productos del combo' : '🛒 El cliente lleva'"
            :ayuda="form.tipo === 'combo'
              ? 'Todos estos productos juntos tienen el precio especial. Puedes poner más de una unidad de cada uno.'
              : 'La promoción se activa cuando el carrito tiene todo esto (o más).'"
            vacio="Busca abajo un producto y toca su nivel (unidad, caja...) para agregarlo." />

          <PromoProductos v-if="form.tipo === 'regalo'" v-model="form.regalo"
            titulo="🎁 Recibe gratis"
            ayuda="Lo que el sistema agrega solo a la venta, sin costo para el cliente. Se descuenta del stock y cuenta como costo tuyo."
            vacio="Busca abajo el producto que regalas." />

          <!-- Combo: precio -->
          <div v-if="form.tipo === 'combo'" class="rounded-xl border border-gray-200 p-4 bg-gray-50/60">
            <label class="block text-sm font-bold text-gray-700 mb-1" for="promo-precio">💲 Precio del combo (Bs.)</label>
            <input id="promo-precio" v-model.number="form.precio_combo" type="number" min="0.01" step="0.5"
              placeholder="Ej.: 95"
              class="w-full md:w-60 px-4 py-2 rounded-lg border border-gray-200 bg-white focus:outline-none focus:border-brand" />
            <p v-if="form.lleva.length && precioCombo > 0" class="text-sm mt-2"
              :class="precioCombo < precioNormal ? 'text-green-700' : 'text-amber-700 font-bold'">
              <template v-if="precioCombo < precioNormal">
                Normalmente costaría Bs. {{ precioNormal.toFixed(2) }} · el cliente ahorra
                <strong>Bs. {{ (precioNormal - precioCombo).toFixed(2) }}</strong>
              </template>
              <template v-else>
                ⚠️ Normalmente costaría Bs. {{ precioNormal.toFixed(2) }}: este precio no da ningún ahorro y no se aplicaría.
              </template>
            </p>
            <p v-if="form.lleva.length && precioCombo > 0 && precioCombo < costoLleva"
              class="text-sm mt-1 text-red-600 font-bold">
              ⚠️ Esto te cuesta Bs. {{ costoLleva.toFixed(2) }} a ti: vendes por debajo del costo.
            </p>
          </div>

          <!-- Descuento -->
          <div v-if="form.tipo === 'descuento'" class="rounded-xl border border-gray-200 p-4 bg-gray-50/60">
            <div class="block text-sm font-bold text-gray-700 mb-2">🏷️ ¿Cómo se descuenta?</div>
            <div class="flex flex-wrap gap-2 mb-3">
              <button v-for="m in MODOS" :key="m.id" type="button" @click="form.descuento_modo = m.id"
                :aria-pressed="form.descuento_modo === m.id"
                :class="['px-4 py-1.5 rounded-lg text-sm font-bold border transition-colors',
                  form.descuento_modo === m.id ? 'bg-brand text-white border-brand' : 'bg-white text-gray-600 border-gray-200 hover:bg-brand-tint']">
                {{ m.texto }}
              </button>
            </div>
            <label class="block text-sm font-bold text-gray-700 mb-1" for="promo-valor">{{ modoActual.etiqueta }}</label>
            <input id="promo-valor" v-model.number="form.descuento_valor" type="number" min="0.01"
              :step="form.descuento_modo === 'gratis' ? 1 : 0.5" :placeholder="modoActual.ejemplo"
              class="w-full md:w-60 px-4 py-2 rounded-lg border border-gray-200 bg-white focus:outline-none focus:border-brand" />
            <p class="text-xs text-gray-500 mt-2">{{ modoActual.ayuda }}</p>
            <p v-if="ahorroPorVez > 0" class="text-sm mt-2 text-green-700">
              Cada vez que se aplica, el cliente ahorra <strong>Bs. {{ ahorroPorVez.toFixed(2) }}</strong>.
            </p>
          </div>

          <!-- Vigencia -->
          <div class="rounded-xl border border-gray-200 p-4 bg-gray-50/60">
            <label class="flex items-center gap-2 cursor-pointer">
              <input type="checkbox" v-model="form.limitar" class="w-4 h-4" />
              <span class="font-bold text-gray-800">📅 Limitar cuándo vale</span>
              <span class="text-xs text-gray-500">(si no, vale siempre)</span>
            </label>

            <div v-if="form.limitar" class="mt-4 flex flex-col gap-4">
              <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label class="block text-xs font-bold text-gray-600 mb-1" for="promo-desde">Desde el día</label>
                  <input id="promo-desde" v-model="form.fecha_inicio" type="date"
                    class="w-full px-3 py-2 rounded-lg border border-gray-200 bg-white focus:outline-none focus:border-brand" />
                </div>
                <div>
                  <label class="block text-xs font-bold text-gray-600 mb-1" for="promo-hasta">Hasta el día (inclusive)</label>
                  <input id="promo-hasta" v-model="form.fecha_fin" type="date" :min="form.fecha_inicio || undefined"
                    class="w-full px-3 py-2 rounded-lg border border-gray-200 bg-white focus:outline-none focus:border-brand" />
                </div>
              </div>

              <div>
                <div class="text-xs font-bold text-gray-600 mb-1">Solo estos días (si no marcas ninguno, todos)</div>
                <div class="flex flex-wrap gap-2">
                  <button v-for="d in DIAS" :key="d.n" type="button" :title="d.nombre" :aria-label="d.nombre"
                    :aria-pressed="form.dias.includes(d.n)" @click="alternarDia(d.n)"
                    :class="['w-10 h-10 rounded-full text-sm font-black border transition-colors',
                      form.dias.includes(d.n) ? 'bg-brand text-white border-brand' : 'bg-white text-gray-600 border-gray-200 hover:bg-brand-tint']">
                    {{ d.letra }}
                  </button>
                </div>
              </div>

              <div>
                <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div>
                    <label class="block text-xs font-bold text-gray-600 mb-1" for="promo-hora-desde">Desde la hora</label>
                    <input id="promo-hora-desde" v-model="form.hora_inicio" type="time"
                      class="w-full px-3 py-2 rounded-lg border border-gray-200 bg-white focus:outline-none focus:border-brand" />
                  </div>
                  <div>
                    <label class="block text-xs font-bold text-gray-600 mb-1" for="promo-hora-hasta">Hasta la hora</label>
                    <input id="promo-hora-hasta" v-model="form.hora_fin" type="time"
                      class="w-full px-3 py-2 rounded-lg border border-gray-200 bg-white focus:outline-none focus:border-brand" />
                  </div>
                </div>
                <p class="text-xs text-gray-500 mt-1">
                  Si la hora final es menor que la inicial, cruza la medianoche (ej.: de 22:00 a 02:00 vale de noche
                  y madrugada, y la madrugada cuenta como parte del día anterior).
                </p>
              </div>
            </div>
          </div>

          <!-- Opciones -->
          <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label class="block text-sm font-bold text-gray-700 mb-1" for="promo-limite">🔢 Máximo por venta (opcional)</label>
              <input id="promo-limite" v-model.number="form.limite_por_venta" type="number" min="1" max="999" step="1"
                placeholder="Sin límite"
                class="w-full px-4 py-2 rounded-lg border border-gray-200 focus:outline-none focus:border-brand" />
              <p class="text-xs text-gray-500 mt-1">Cuántas veces se puede aplicar en una misma venta.</p>
            </div>
            <div>
              <label class="block text-sm font-bold text-gray-700 mb-1" for="promo-prioridad">⭐ Prioridad</label>
              <input id="promo-prioridad" v-model.number="form.prioridad" type="number" min="-100" max="100" step="1"
                class="w-full px-4 py-2 rounded-lg border border-gray-200 focus:outline-none focus:border-brand" />
              <p class="text-xs text-gray-500 mt-1">
                Si dos promociones compiten por los mismos productos gana la que más le ahorra al cliente;
                la prioridad (mayor = primero) solo desempata.
              </p>
            </div>
          </div>

          <label class="flex items-center gap-2 cursor-pointer">
            <input type="checkbox" v-model="form.activa" class="w-4 h-4" />
            <span class="font-bold text-gray-800">Activa</span>
            <span class="text-xs text-gray-500">(desmárcala para guardarla sin que se aplique todavía)</span>
          </label>

          <!-- Resumen -->
          <div class="bg-brand-bg border-2 border-brand rounded-xl p-4">
            <div class="text-xs font-black text-brand-dark uppercase tracking-widest mb-1">Así quedaría</div>
            <div class="font-bold text-ink">{{ resumen }}</div>
            <div v-if="form.tipo === 'regalo' && costoRegalo > 0" class="text-xs text-gray-600 mt-1">
              💡 Cada vez que se regala te cuesta Bs. {{ costoRegalo.toFixed(2) }} (el cliente "recibe" Bs. {{ valorRegalo.toFixed(2) }} a precio de venta).
            </div>
          </div>
        </div>

        <footer class="px-6 py-4 border-t border-brand-soft flex flex-wrap items-center justify-end gap-3">
          <div v-if="mensajeForm" class="flex-1 min-w-[12rem] text-sm font-bold text-red-600" role="alert">
            ⚠️ {{ mensajeForm }}
          </div>
          <button @click="cerrarForm" :disabled="guardando"
            class="py-2 px-5 rounded-lg font-bold border border-gray-200 text-gray-600 hover:bg-gray-50 disabled:opacity-50">
            Cancelar
          </button>
          <button @click="guardar" :disabled="guardando"
            class="py-2 px-6 rounded-lg font-bold bg-brand hover:bg-brand-dark text-white disabled:opacity-50 transition-colors">
            {{ guardando ? '⏳ Guardando...' : '💾 Guardar promoción' }}
          </button>
        </footer>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import promocionesService from '@/services/promocionesService'
import PromoProductos from '@/components/PromoProductos.vue'

// ── Textos y opciones ─────────────────────────────────────────────
const TIPOS = {
  regalo: {
    icono: '🎁', nombre: 'Regalo',
    ejemplo: 'Si lleva un ron y una coca, le regalas hielo.',
    clase: 'bg-amber-50 text-amber-700 border-amber-200',
  },
  combo: {
    icono: '📦', nombre: 'Combo a precio fijo',
    ejemplo: 'Fernet + 2 Coca-Colas por Bs. 95.',
    clase: 'bg-blue-50 text-blue-700 border-blue-200',
  },
  descuento: {
    icono: '🏷️', nombre: 'Descuento por cantidad',
    ejemplo: '2x1, 3x2, 10% o Bs. 5 menos al llevar varios.',
    clase: 'bg-purple-50 text-purple-700 border-purple-200',
  },
}

const ESTADOS = {
  vigente: { texto: '● Vigente ahora', clase: 'bg-green-50 text-green-700 border-green-200' },
  fuera_de_horario: { texto: '⏰ Fuera de horario', clase: 'bg-amber-50 text-amber-700 border-amber-200' },
  programada: { texto: '📅 Programada', clase: 'bg-blue-50 text-blue-700 border-blue-200' },
  vencida: { texto: '⌛ Vencida', clase: 'bg-gray-100 text-gray-600 border-gray-200' },
  pausada: { texto: '⏸ Pausada', clase: 'bg-gray-100 text-gray-600 border-gray-200' },
}

const FILTROS = [
  { id: 'todas', texto: 'Todas' },
  { id: 'vigente', texto: 'Vigentes ahora' },
  { id: 'pausada', texto: 'Pausadas' },
  { id: 'otras', texto: 'Fuera de fecha u horario' },
]

const MODOS = [
  {
    id: 'porcentaje', texto: '% Porcentaje', etiqueta: 'Porcentaje de descuento', ejemplo: 'Ej.: 10',
    ayuda: 'Se descuenta ese porcentaje del precio normal de los productos de la promoción.',
  },
  {
    id: 'monto', texto: 'Bs. Monto fijo', etiqueta: 'Bolivianos de descuento', ejemplo: 'Ej.: 5',
    ayuda: 'Se descuentan esos bolivianos cada vez que se junta lo que lleva el cliente.',
  },
  {
    id: 'gratis', texto: '🎉 Unidades gratis (2x1, 3x2)', etiqueta: 'Unidades gratis por cada grupo', ejemplo: 'Ej.: 1',
    ayuda: '2x1: pon 2 unidades en "El cliente lleva" y 1 gratis. 3x2: pon 3 y 1 gratis. Si son productos distintos, regala el más barato.',
  },
]

const DIAS = [
  { n: 1, letra: 'L', nombre: 'Lunes' }, { n: 2, letra: 'M', nombre: 'Martes' },
  { n: 3, letra: 'M', nombre: 'Miércoles' }, { n: 4, letra: 'J', nombre: 'Jueves' },
  { n: 5, letra: 'V', nombre: 'Viernes' }, { n: 6, letra: 'S', nombre: 'Sábado' },
  { n: 7, letra: 'D', nombre: 'Domingo' },
]

// ── Lista ─────────────────────────────────────────────────────────
const promos = ref([])
const instalado = ref(true)
const cargando = ref(true)
const error = ref('')
const filtro = ref('todas')
const ocupado = ref(null)
const aviso = ref('')
let temporizadorAviso = null

const mostrarAviso = (texto) => {
  aviso.value = texto
  clearTimeout(temporizadorAviso)
  temporizadorAviso = setTimeout(() => (aviso.value = ''), 3500)
}

const mensajeDe = (e, porDefecto) => {
  const detalle = e?.response?.data?.detail
  if (typeof detalle === 'string' && detalle) return detalle
  if (!e?.response) return 'No se pudo conectar con el servidor. Revisa tu conexión.'
  return porDefecto
}

const cargar = async () => {
  error.value = ''
  cargando.value = true
  try {
    const datos = await promocionesService.listar()
    instalado.value = datos.instalado !== false
    promos.value = datos.promociones || []
  } catch (e) {
    error.value = mensajeDe(e, 'No se pudieron cargar las promociones.')
  } finally {
    cargando.value = false
  }
}

const OTRAS = ['programada', 'vencida', 'fuera_de_horario']
const coincide = (p, id) =>
  id === 'todas' || (id === 'otras' ? OTRAS.includes(p.estado) : p.estado === id)
const contar = (id) => promos.value.filter((p) => coincide(p, id)).length
const visibles = computed(() => promos.value.filter((p) => coincide(p, filtro.value)))

const pausarOActivar = async (p) => {
  ocupado.value = p.id
  try {
    await promocionesService.pausarOActivar(p.id, !p.activa)
    await cargar()
    mostrarAviso(p.activa ? '⏸ Promoción pausada' : '▶ Promoción activada')
  } catch (e) {
    error.value = mensajeDe(e, 'No se pudo cambiar el estado de la promoción.')
  } finally {
    ocupado.value = null
  }
}

const borrar = async (p) => {
  if (!confirm(`¿Eliminar la promoción «${p.nombre}»?\n\nLas ventas ya hechas con ella conservan su nombre. Si solo quieres dejar de usarla por un tiempo, mejor ponla en pausa.`)) return
  ocupado.value = p.id
  try {
    await promocionesService.borrar(p.id)
    await cargar()
    mostrarAviso('🗑️ Promoción eliminada')
  } catch (e) {
    error.value = mensajeDe(e, 'No se pudo eliminar la promoción.')
  } finally {
    ocupado.value = null
  }
}

// ── Formulario ────────────────────────────────────────────────────
const formVacio = (tipo = 'regalo') => ({
  id: null, nombre: '', descripcion: '', tipo, activa: true,
  lleva: [], regalo: [],
  precio_combo: null, descuento_modo: 'porcentaje', descuento_valor: null,
  limitar: false, fecha_inicio: '', fecha_fin: '', dias: [], hora_inicio: '', hora_fin: '',
  limite_por_venta: null, prioridad: 0,
})

const mostrarForm = ref(false)
const form = ref(formVacio())
const guardando = ref(false)
const mensajeForm = ref('')

const abrirNueva = (tipo = 'regalo') => {
  form.value = formVacio(tipo)
  mensajeForm.value = ''
  mostrarForm.value = true
}

const hora = (h) => (h ? String(h).slice(0, 5) : '')

const abrirEditar = (p) => {
  const itemsDe = (rol) => p.items.filter((i) => i.rol === rol).map((i) => ({ ...i }))
  const f = {
    id: p.id, nombre: p.nombre, descripcion: p.descripcion || '', tipo: p.tipo, activa: p.activa,
    lleva: itemsDe('lleva'), regalo: itemsDe('regalo'),
    precio_combo: p.precio_combo ?? null, descuento_modo: p.descuento_modo || 'porcentaje',
    descuento_valor: p.descuento_valor ?? null,
    limitar: false, fecha_inicio: p.fecha_inicio || '', fecha_fin: p.fecha_fin || '',
    dias: [...(p.dias_semana || [])], hora_inicio: hora(p.hora_inicio), hora_fin: hora(p.hora_fin),
    limite_por_venta: p.limite_por_venta ?? null, prioridad: p.prioridad || 0,
  }
  f.limitar = !!(f.fecha_inicio || f.fecha_fin || f.dias.length || f.hora_inicio || f.hora_fin)
  form.value = f
  mensajeForm.value = ''
  mostrarForm.value = true
}

const cerrarForm = () => {
  if (guardando.value) return
  mostrarForm.value = false
}

const alternarDia = (n) => {
  const dias = form.value.dias
  form.value.dias = dias.includes(n) ? dias.filter((d) => d !== n) : [...dias, n].sort((a, b) => a - b)
}

const modoActual = computed(() => MODOS.find((m) => m.id === form.value.descuento_modo) || MODOS[0])

// Cuentas de ayuda (el servidor vuelve a calcular todo al cobrar)
const suma = (lista, campo) =>
  lista.reduce((acc, i) => acc + (Number(i[campo]) || 0) * (Number(i.cantidad) || 0), 0)
const precioNormal = computed(() => suma(form.value.lleva, 'precio_venta'))
const costoLleva = computed(() => suma(form.value.lleva, 'precio_compra'))
const valorRegalo = computed(() => suma(form.value.regalo, 'precio_venta'))
const costoRegalo = computed(() => suma(form.value.regalo, 'precio_compra'))
const precioCombo = computed(() => Number(form.value.precio_combo) || 0)

const ahorroPorVez = computed(() => {
  const f = form.value
  if (f.tipo !== 'descuento' || !f.lleva.length) return 0
  const valor = Number(f.descuento_valor) || 0
  if (valor <= 0) return 0
  const base = precioNormal.value
  if (f.descuento_modo === 'porcentaje') return Math.min(base, (base * Math.min(valor, 100)) / 100)
  if (f.descuento_modo === 'monto') return Math.min(base, valor)
  // gratis: las unidades más baratas del grupo
  const unidades = []
  for (const i of f.lleva) {
    for (let k = 0; k < (Number(i.cantidad) || 0) && unidades.length < 2000; k++) unidades.push(Number(i.precio_venta) || 0)
  }
  unidades.sort((a, b) => a - b)
  return unidades.slice(0, Math.max(0, Math.trunc(valor))).reduce((acc, x) => acc + x, 0)
})

const textoItems = (lista) =>
  lista
    .map((i) => `${i.cantidad} ${i.nombre || 'producto'}${i.nivel && i.nivel !== 'unidad' ? ` (${i.nivel})` : ''}`)
    .join(' + ')

const resumen = computed(() => {
  const f = form.value
  if (!f.lleva.length) return 'Elige qué productos tiene que llevar el cliente.'
  const quien = textoItems(f.lleva)
  if (f.tipo === 'regalo') {
    return f.regalo.length ? `Si lleva ${quien} → recibe gratis ${textoItems(f.regalo)}.` : 'Elige qué producto se regala.'
  }
  if (f.tipo === 'combo') {
    return precioCombo.value > 0 ? `${quien} por Bs. ${precioCombo.value.toFixed(2)}.` : 'Pon el precio del combo.'
  }
  const valor = Number(f.descuento_valor) || 0
  if (valor <= 0) return 'Pon cuánto se descuenta.'
  if (f.descuento_modo === 'porcentaje') return `Si lleva ${quien} → ${valor}% de descuento.`
  if (f.descuento_modo === 'monto') return `Si lleva ${quien} → Bs. ${valor.toFixed(2)} de descuento.`
  return `Si lleva ${quien} → ${Math.trunc(valor)} gratis (la más barata).`
})

// Lo que se manda al servidor (él vuelve a validar todo y responde con el motivo si algo está mal)
const nulo = (v) => (v === '' || v === null || v === undefined || Number.isNaN(v) ? null : Number(v))

const construirPayload = () => {
  const f = form.value
  const filas = (lista) => lista.map((i) => ({ nivel_id: i.nivel_id, cantidad: Math.trunc(Number(i.cantidad)) || 1 }))
  const con = f.limitar
  return {
    nombre: f.nombre.trim(),
    descripcion: f.descripcion.trim() || null,
    tipo: f.tipo,
    activa: f.activa,
    lleva: filas(f.lleva),
    regalo: f.tipo === 'regalo' ? filas(f.regalo) : [],
    precio_combo: f.tipo === 'combo' ? nulo(f.precio_combo) : null,
    descuento_modo: f.tipo === 'descuento' ? f.descuento_modo : null,
    descuento_valor: f.tipo === 'descuento' ? nulo(f.descuento_valor) : null,
    fecha_inicio: con && f.fecha_inicio ? f.fecha_inicio : null,
    fecha_fin: con && f.fecha_fin ? f.fecha_fin : null,
    dias_semana: con ? [...f.dias].sort((a, b) => a - b) : [],
    hora_inicio: con && f.hora_inicio ? f.hora_inicio : null,
    hora_fin: con && f.hora_fin ? f.hora_fin : null,
    limite_por_venta: nulo(f.limite_por_venta),
    prioridad: Math.trunc(nulo(f.prioridad) ?? 0),
  }
}

// Lo mínimo que se revisa aquí; el resto lo revisa el servidor
const problema = () => {
  const f = form.value
  if (f.nombre.trim().length < 2) return 'Escribe un nombre para la promoción.'
  if (!f.lleva.length) return 'Elige al menos un producto que el cliente lleve.'
  if (f.lleva.concat(f.regalo).some((i) => !i.nombre)) return 'Hay un producto eliminado en la lista: quítalo para poder guardar.'
  if (f.tipo === 'regalo' && !f.regalo.length) return 'Elige qué producto se regala.'
  if (f.tipo === 'combo' && !(precioCombo.value > 0)) return 'Pon el precio del combo.'
  if (f.tipo === 'descuento' && !(Number(f.descuento_valor) > 0)) return 'Pon cuánto se descuenta.'
  return ''
}

const guardar = async () => {
  mensajeForm.value = problema()
  if (mensajeForm.value) return
  guardando.value = true
  try {
    const datos = construirPayload()
    if (form.value.id) await promocionesService.editar(form.value.id, datos)
    else await promocionesService.crear(datos)
    mostrarForm.value = false
    await cargar()
    mostrarAviso('✅ Promoción guardada')
  } catch (e) {
    mensajeForm.value = mensajeDe(e, 'No se pudo guardar la promoción. Revisa los datos e inténtalo de nuevo.')
  } finally {
    guardando.value = false
  }
}

onMounted(cargar)
onBeforeUnmount(() => clearTimeout(temporizadorAviso))
</script>
