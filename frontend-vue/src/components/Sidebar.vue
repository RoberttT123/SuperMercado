<template>

  <!-- ═══════════════════════════════════════
       VENDEDOR — Overlay móvil
  ════════════════════════════════════════ -->
  <div v-if="esVendedor">

    <!-- Botón flotante abrir -->
    <button
      v-if="!sidebarAbierto"
      @click="sidebarAbierto = true"
      class="fixed top-4 left-4 z-50 w-10 h-10 bg-brand text-white rounded-xl shadow-lg flex items-center justify-center font-black text-sm hover:bg-brand-dark transition-colors"
    >
      ☰
    </button>

    <!-- Overlay oscuro -->
    <div
      v-if="sidebarAbierto"
      @click="sidebarAbierto = false"
      class="fixed inset-0 bg-black/40 z-40 backdrop-blur-sm"
    ></div>

    <!-- Panel vendedor -->
    <aside
      :class="[
        sidebarAbierto ? 'translate-x-0' : '-translate-x-full',
        'fixed top-0 left-0 h-screen w-[280px] z-50 bg-gradient-to-b from-side-from to-side-to border-r-2 border-side-line flex flex-col justify-between shadow-2xl transition-transform duration-300'
      ]"
    >
      <div>
        <!-- Header -->
        <div class="bg-gradient-to-br from-side-head-from to-side-head-to shadow-[0_2px_0_0_var(--color-side-edge)] pt-4 pb-6 px-5 text-center rounded-b-[28px] relative">
          <button
            @click="sidebarAbierto = false"
            class="absolute top-3 right-3 w-8 h-8 bg-white/20 text-white rounded-lg flex items-center justify-center hover:bg-white/30 transition-colors font-black"
          >✕</button>

          <template v-if="ui.logoRedondo">
            <img :src="ui.logo" alt="Logo"
              class="w-20 h-20 object-cover rounded-full mx-auto block mb-3 bg-white border-4 border-white/30"
              @error="handleImageError" v-if="hasLogo"
            />
            <div v-else class="w-20 h-20 rounded-full mx-auto mb-3 bg-white flex items-center justify-center text-3xl">{{ ui.icono }}</div>
            <h1 class="text-side-head-text font-black text-base tracking-wide uppercase">{{ ui.nombre }}</h1>
          </template>
          <img v-else :src="ui.logo" :alt="ui.nombre" class="h-16 w-auto max-w-full object-contain mx-auto block mb-2" />
          <p class="text-side-head-sub text-xs italic mt-1">{{ ui.slogan }}</p>
        </div>

        <!-- Info vendedor -->
        <div class="mx-4 mt-5 bg-side-solid rounded-2xl p-4 border border-side-vline shadow-sm">
          <div class="flex items-center gap-3">
            <div class="w-10 h-10 bg-brand-tint rounded-full flex items-center justify-center text-xl border border-side-vline">
              👤
            </div>
            <div>
              <div class="font-black text-side-card-text text-sm">{{ authStore.user?.username }}</div>
              <div class="text-xs text-side-hi font-bold uppercase tracking-wide">Vendedor</div>
            </div>
          </div>
        </div>

        <!-- Menú vendedor -->
        <div class="mt-6 px-4">
          <div class="text-[10px] font-extrabold tracking-widest uppercase text-side-title mb-3 px-1">
            Mis opciones
          </div>
          <nav class="flex flex-col gap-2">
            <router-link
              v-if="negocio.puede('pedidos')"
              to="/pedidos"
              @click="sidebarAbierto = false"
              class="nav-link-vendedor"
              active-class="nav-active-vendedor"
            >
              <span class="text-2xl">📋</span>
              <div>
                <div class="font-bold text-sm">Mis Pedidos</div>
                <div class="text-xs text-gray-400">Preventa y gestión de entregas</div>
              </div>
            </router-link>

            <router-link
              v-if="negocio.puede('clientes')"
              to="/clientes"
              @click="sidebarAbierto = false"
              class="nav-link-vendedor"
              active-class="nav-active-vendedor"
            >
              <span class="text-2xl">👥</span>
              <div>
                <div class="font-bold text-sm">Clientes</div>
                <div class="text-xs text-gray-400">Buscar o registrar clientes</div>
              </div>
            </router-link>
          </nav>
        </div>
      </div>

      <!-- Footer vendedor -->
      <div class="p-4">
        <button
          @click="handleLogout"
          class="w-full flex items-center justify-center gap-2 bg-red-50 hover:bg-red-100 text-red-500 font-bold py-3 rounded-xl transition-colors border border-red-200"
        >
          🚪 Cerrar Sesión
        </button>
        <div class="text-center text-[10px] text-side-faint mt-3">
          {{ ui.nombre }} &bull; {{ ui.ciudad }}
        </div>
      </div>
    </aside>
  </div>


  <!-- ═══════════════════════════════════════
       ADMIN / CAJERO — Sidebar fijo colapsable
  ════════════════════════════════════════ -->
  <aside
    v-else
    :class="[
      isCollapsed ? 'w-[80px]' : 'w-[260px]',
      'barra-lateral h-screen bg-gradient-to-b from-side-from to-side-to border-r-2 border-side-line flex flex-col justify-between overflow-y-auto overflow-x-hidden transition-all duration-300'
    ]"
  >
    <div>
      <!-- Logo -->
      <div class="bg-gradient-to-br from-side-head-from to-side-head-to shadow-[0_2px_0_0_var(--color-side-edge)] pt-2 pb-4 px-4 text-center rounded-b-[24px]">
        <div :class="['flex mb-2', isCollapsed ? 'justify-center' : 'justify-end']">
          <button
            @click="isCollapsed = !isCollapsed"
            class="p-1.5 rounded-lg bg-white/20 text-white hover:bg-white/30 transition-colors text-[10px] shadow-sm"
          >
            {{ isCollapsed ? '>>' : '<<' }}
          </button>
        </div>

        <!-- Menú colapsado: solo el icono del negocio -->
        <img v-if="isCollapsed" :src="ui.favicon" alt="Logo" class="w-12 h-12 object-cover rounded-xl mx-auto block mb-2 bg-white" />

        <!-- Menú abierto: el logo del negocio -->
        <template v-else>
          <template v-if="ui.logoRedondo">
            <img :src="ui.logo" alt="Logo"
              class="w-[180px] h-[180px] object-cover rounded-full mx-auto block mb-2 bg-white"
              @error="handleImageError" v-if="hasLogo"
            />
            <div v-else class="w-[100px] h-[100px] rounded-full mx-auto mb-2 bg-white flex items-center justify-center text-2xl">{{ ui.icono }}</div>
            <h1 class="text-side-head-text font-black text-sm tracking-[0.1em] mt-2 uppercase">{{ ui.nombre }}</h1>
          </template>
          <img v-else :src="ui.logo" :alt="ui.nombre" class="w-full max-w-[210px] h-auto object-contain mx-auto block mb-1" />
          <p class="text-side-head-sub text-[10px] italic mt-1">{{ ui.slogan }}</p>
        </template>
      </div>

      <!-- Rol actual (solo cajero, para que sepa que su vista está limitada) -->
      <div v-if="esCajero && !isCollapsed" class="mx-3 mt-3 text-center">
        <span class="inline-block bg-side-pill-bg border border-side-line text-side-pill text-[10px] font-bold uppercase tracking-wide px-3 py-1 rounded-full">
          Cajero — {{ authStore.user?.username }}
        </span>
      </div>

      <!-- Estado caja -->
      <div v-if="!isCollapsed">
        <div v-if="cajaStore.cajaAbierta"
          class="bg-side-card border border-side-ok-line border-l-[4px] border-l-side-ok rounded-xl py-2 px-3 mx-3 mt-4">
          <div class="text-[9px] uppercase tracking-wider text-side-card-title mb-1 flex items-center">
            <span class="w-2 h-2 rounded-full bg-side-ok mr-2"></span> Caja abierta
          </div>
          <div class="text-xs font-bold text-side-card-text">Bs. {{ cajaStore.montoInicial.toFixed(2) }}</div>
          <div class="text-[10px] text-side-card-sub">Cajero: {{ cajaStore.cajero }}</div>
        </div>
        <div v-else
          class="bg-side-warn-bg border border-side-warn-line border-l-[4px] border-l-side-warn rounded-xl py-2 px-3 mx-3 mt-4">
          <div class="text-[9px] uppercase tracking-wider text-side-card-title mb-1">Caja cerrada</div>
          <div class="text-xs font-bold text-side-card-text">Abre para vender</div>
        </div>
      </div>
      <div v-else class="flex justify-center mt-4">
        <span :title="cajaStore.cajaAbierta ? 'Caja abierta' : 'Caja cerrada'">
          {{ cajaStore.cajaAbierta ? '🟢' : '🔴' }}
        </span>
      </div>

      <!-- Menú: solo lo que este rol puede usar en este negocio -->
      <div class="mt-5">
        <div v-if="!isCollapsed"
          class="text-[10px] font-extrabold tracking-[0.14em] uppercase text-side-title px-5 mb-2">
          Menú
        </div>
        <nav class="flex flex-col gap-1 px-2">
          <router-link
            v-for="item in menu"
            :key="item.pantalla"
            :to="item.ruta"
            class="nav-link relative"
            active-class="nav-active"
            :title="item.titulo || item.texto"
          >
            {{ item.icono }} <span v-if="!isCollapsed">{{ item.texto }}</span>
            <!-- Pedidos de los vendedores que esperan entrega -->
            <span
              v-if="item.pantalla === 'pedidos_vendedores' && pedidosEsperando > 0"
              :class="isCollapsed ? 'absolute top-1 right-1 w-2.5 h-2.5' : 'ml-auto min-w-5 h-5 px-1.5 text-[10px]'"
              class="bg-red-500 text-white font-black rounded-full flex items-center justify-center"
              :title="pedidosEsperando + (pedidosEsperando === 1 ? ' pedido esperando entrega' : ' pedidos esperando entrega')"
              data-prueba="insignia-pedidos"
            >
              <template v-if="!isCollapsed">{{ pedidosEsperando }}</template>
            </span>
          </router-link>
        </nav>
      </div>
    </div>

    <!-- Footer -->
    <div class="pb-4">
      <div v-if="!isCollapsed"
        class="bg-side-card border border-side-line rounded-xl py-2 px-3 mx-3 mb-2">
        <div class="text-[9px] uppercase text-side-faint">Ventas hoy</div>
        <div class="text-sm font-extrabold text-side-pill">Bs. {{ cajaStore.ventasTotalesHoy.toFixed(2) }}</div>
      </div>
      <div v-else class="text-center text-xl pb-2">📈</div>

      <button
        @click="handleLogout"
        class="flex items-center gap-2 mx-3 px-3 py-2 rounded-xl text-[11px] font-bold text-red-500 hover:bg-red-500/10 transition-colors w-[calc(100%-24px)]"
        :class="isCollapsed ? 'justify-center' : ''"
        title="Cerrar Sesión"
      >
        <span>🚪</span>
        <span v-if="!isCollapsed">Cerrar Sesión</span>
      </button>

      <div v-if="!isCollapsed" class="text-center text-[9px] text-side-faint px-4">
        {{ ui.nombre }} &bull; {{ ui.ciudad }}
      </div>
    </div>
  </aside>

</template>

<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/authStore'
import { useCajaStore } from '@/stores/cajaStore'
import { useNegocioStore } from '@/stores/negocioStore'
import { usePedidosVendedoresStore } from '@/stores/pedidosVendedoresStore'
import { vigilarActividad, anotarActividad, hayActividadReciente } from '@/lib/actividad'

const router = useRouter()
const authStore = useAuthStore()
const cajaStore = useCajaStore()
const negocio = useNegocioStore()
const pedidosStore = usePedidosVendedoresStore()

// Nombre, logo y eslogan del negocio con el que se inició sesión
const ui = computed(() => negocio.ui)

const isCollapsed = ref(false)
const sidebarAbierto = ref(false)
const hasLogo = ref(true)
const handleImageError = () => { hasLogo.value = false }

const rol = computed(() => authStore.user?.role)
const esCajero = computed(() => rol.value === 'cajero')
const esVendedor = computed(() => rol.value === 'vendedor')

// Todas las pantallas posibles; cada negocio muestra solo las que su rol puede usar
// (eso se define en el backend: backend-pdf/app/negocios.py)
const MENU = [
  { pantalla: 'dashboard', ruta: '/', icono: '🏠', texto: 'Dashboard' },
  { pantalla: 'caja', ruta: '/caja', icono: '💵', texto: 'Control de Caja', titulo: 'Caja' },
  { pantalla: 'inventario', ruta: '/inventario', icono: '📦', texto: 'Inventario' },
  { pantalla: 'promociones', ruta: '/promociones', icono: '🎁', texto: 'Promociones' },
  { pantalla: 'pos', ruta: '/pos', icono: '🛒', texto: 'Punto de Venta', titulo: 'POS' },
  { pantalla: 'clientes', ruta: '/clientes', icono: '👥', texto: 'Clientes' },
  { pantalla: 'pedidos_vendedores', ruta: '/pedidos-vendedores', icono: '📋', texto: 'Pedidos', titulo: 'Pedidos de los vendedores' },
  { pantalla: 'reportes', ruta: '/reportes', icono: '📊', texto: 'Reportes' },
  { pantalla: 'proveedores', ruta: '/proveedores', icono: '🏭', texto: 'Proveedores' },
  { pantalla: 'historial', ruta: '/historial', icono: '🕑', texto: 'Historial', titulo: 'Historial de movimientos' },
]
const menu = computed(() => MENU.filter((item) => negocio.puede(item.pantalla)))

// Numerito rojo de «Pedidos»: cuántos pedidos de vendedores esperan entrega.
// Solo para quien tiene esa pantalla; se actualiza solo cada minuto mientras la pestaña se ve y alguien
// está usando el sistema (si nadie toca nada por 30 minutos se pausa, para no mantener viva una sesión abandonada).
const verPedidos = computed(() => !esVendedor.value && negocio.puede('pedidos_vendedores'))
const pedidosEsperando = computed(() => (verPedidos.value ? pedidosStore.pendientes : 0))
vigilarActividad()
const contarPedidos = () => {
  if (verPedidos.value && !document.hidden && hayActividadReciente()) pedidosStore.actualizarConteo()
}
// Al volver a esta pestaña se actualiza al instante (volver ya cuenta como actividad)
const alVolverALaPestana = () => {
  if (!document.hidden) anotarActividad()
  contarPedidos()
}
watch(verPedidos, (si) => { if (si) contarPedidos() }, { immediate: true })
let relojPedidos = null

onMounted(async () => {
  relojPedidos = setInterval(contarPedidos, 60_000)
  document.addEventListener('visibilitychange', alVolverALaPestana)
  if (!esVendedor.value) {
    await cajaStore.cargarEstado()
  }
})

onBeforeUnmount(() => {
  clearInterval(relojPedidos)
  document.removeEventListener('visibilitychange', alVolverALaPestana)
})

const handleLogout = () => {
  authStore.logout()
  router.push('/login')
}
</script>

<style scoped>
/* Admin / Cajero */
.barra-lateral {
  box-shadow: var(--side-shadow);
}
.nav-link {
  display: flex;
  align-items: center;
  gap: 10px;
  border-radius: 10px;
  padding: 0.65rem 0.85rem;
  color: var(--color-side-text);
  font-size: 0.85rem;
  font-weight: 500;
  text-decoration: none;
  transition: all 0.2s ease;
}
.nav-link:hover {
  background: var(--color-side-hover);
  color: var(--color-side-hi);
}
.nav-active {
  background: var(--color-side-active) !important;
  color: var(--color-side-active-text) !important;
  box-shadow: 0 2px 5px rgba(0, 0, 0, 0.05) !important;
  font-weight: 700 !important;
}

/* Vendedor */
.nav-link-vendedor {
  display: flex;
  align-items: center;
  gap: 14px;
  border-radius: 16px;
  padding: 1rem 1.2rem;
  color: var(--color-side-text);
  text-decoration: none;
  transition: all 0.2s ease;
  background: var(--color-side-solid);
  border: 1px solid var(--color-side-vline);
  box-shadow: 0 1px 3px rgba(0,0,0,0.05);
}
.nav-link-vendedor:hover {
  background: var(--color-side-vhover);
  border-color: var(--color-side-hi);
}
.nav-active-vendedor {
  background: var(--color-side-vhover) !important;
  border-color: var(--color-side-hi) !important;
  color: var(--color-side-vactive) !important;
  box-shadow: var(--side-vactive-shadow) !important;
}
</style>
