import { createRouter, createWebHashHistory } from 'vue-router'
import DashboardView from '../views/DashboardView.vue'
import LoginView from '@/views/LoginView.vue'
import { useNegocioStore } from '@/stores/negocioStore'
import { destinoDeEntrada, esNegocioValido } from '@/negocios'

// Cada ruta lleva en meta.pantalla el nombre de la pantalla. Qué roles pueden verla
// NO se decide aquí: depende del negocio y lo manda el servidor (/negocio/config),
// que se configura en backend-pdf/app/negocios.py.
const router = createRouter({
  history: createWebHashHistory(import.meta.env.BASE_URL),
  routes: [
    {
      // /login → elegir negocio · /login/cori o /login/bolomarket → directo a su pantalla de ingreso
      path: '/login/:negocio?',
      name: 'login',
      component: LoginView
    },
    {
      path: '/',
      name: 'dashboard',
      component: DashboardView,
      meta: { requiereAuth: true, pantalla: 'dashboard' }
    },
    {
      path: '/inventario',
      name: 'inventario',
      component: () => import('../views/InventarioView.vue'),
      meta: { requiereAuth: true, pantalla: 'inventario' }
    },
    {
      path: '/promociones',
      name: 'promociones',
      component: () => import('../views/PromocionesView.vue'),
      meta: { requiereAuth: true, pantalla: 'promociones' }
    },
    {
      path: '/reportes',
      name: 'reportes',
      component: () => import('../views/ReportesView.vue'),
      meta: { requiereAuth: true, pantalla: 'reportes' }
    },
    {
      path: '/proveedores',
      name: 'proveedores',
      component: () => import('../views/ProveedoresView.vue'),
      meta: { requiereAuth: true, pantalla: 'proveedores' }
    },
    {
      path: '/caja',
      name: 'caja',
      component: () => import('../views/CajaView.vue'),
      meta: { requiereAuth: true, pantalla: 'caja' }
    },
    {
      path: '/pos',
      name: 'pos',
      component: () => import('../views/PosView.vue'),
      meta: { requiereAuth: true, pantalla: 'pos' }
    },
    {
      path: '/historial',
      name: 'historial',
      component: () => import('../views/HistorialView.vue'),
      meta: { requiereAuth: true, pantalla: 'historial' }
    },
    {
      path: '/clientes',
      name: 'clientes',
      component: () => import('../views/ClientesView.vue'),
      meta: { requiereAuth: true, pantalla: 'clientes' }
    },
    {
      path: '/pedidos',
      name: 'pedidos',
      component: () => import('../views/PedidosView.vue'),
      meta: { requiereAuth: true, pantalla: 'pedidos' }
    },
    {
      // «Pedidos» de la caja (admin y cajero): mirar lo que toman los vendedores. Es otra pantalla que la del vendedor.
      path: '/pedidos-vendedores',
      name: 'pedidos_vendedores',
      component: () => import('../views/PedidosVendedoresView.vue'),
      meta: { requiereAuth: true, pantalla: 'pedidos_vendedores' }
    },
    // ── Catch-all ────────────────────────────────────
    {
      path: '/:pathMatch(.*)*',
      redirect: '/login'
    }
  ]
})

// ─── GUARDIA GLOBAL ───────────────────────────────────────────────────

const cerrarSesionLocal = (negocio) => {
  localStorage.removeItem('token')
  localStorage.removeItem('user')
  negocio.limpiarSesion()
}

router.beforeEach(async (to, from) => {
  const negocio = useNegocioStore()
  const token = localStorage.getItem('token')
  let user = null
  try {
    user = JSON.parse(localStorage.getItem('user') || 'null')
  } catch {
    user = null
  }

  // 1. Sin token → login (se recuerda el último negocio, así que vuelve a su pantalla de ingreso)
  if (to.meta.requiereAuth && !token) {
    return { name: 'login' }
  }

  // 2. Con sesión pero sin saber qué pantallas le tocan (sesión abierta antes de haber dos
  //    negocios, o datos borrados): se le pregunta al servidor.
  if (token && !negocio.config) {
    const cargada = await negocio.cargarConfig()
    if (!cargada && !negocio.usarRespaldo(user?.role)) {
      cerrarSesionLocal(negocio)
      return { name: 'login' }
    }
    if (cargada === false && !localStorage.getItem('token')) return { name: 'login' } // el servidor dijo 401
  }

  if (token) {
    const destino = destinoDeEntrada(negocio.pantallas)

    // 3. Ya logueado intenta ir al login → a su pantalla de entrada…
    //    …salvo que abra el enlace de OTRO negocio (entonces puede ingresar ahí y reemplaza la sesión)
    //    o que ya esté en la pantalla de ingreso y solo cambie de negocio ("← Cambiar de negocio").
    if (to.name === 'login') {
      if (from.name === 'login') return true
      const pedido = to.params.negocio
      const esOtroNegocio = esNegocioValido(pedido) && pedido !== negocio.id
      if (esOtroNegocio) return true
      if (destino) return destino
      cerrarSesionLocal(negocio) // sesión sin ninguna pantalla permitida: no sirve
      return true
    }

    // 4. Pantalla que su rol no puede ver en este negocio → a su pantalla de entrada
    if (to.meta.pantalla && !negocio.puede(to.meta.pantalla)) {
      if (destino && destino.name !== to.name) return destino
      cerrarSesionLocal(negocio)
      return { name: 'login' }
    }
  }

  return true
})

export default router
