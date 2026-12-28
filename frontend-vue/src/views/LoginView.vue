<template>
  <div
    class="relative overflow-hidden min-h-screen flex items-center justify-center p-4"
    :class="negocioId ? 'bg-gradient-to-br from-login-from to-login-to' : 'bg-gradient-to-br from-stone-100 to-stone-300'"
  >

    <!-- Fondo de agua: la fachada del negocio, muy suave. Solo detrás del ingreso de los negocios que tienen
         imagen (BoloMarket); ni la pantalla de elegir negocio ni Almacén Cori la llevan. -->
    <div
      v-if="negocioId && ui.fondo"
      class="login-fondo"
      :class="{ 'login-fondo--lista': fondoListo }"
      :style="{ backgroundImage: `url(${ui.fondo})` }"
      aria-hidden="true"
      data-testid="login-fondo"
    ></div>

    <!-- ═════════════════════════════════════════
         PASO 1 — ¿A qué negocio vas a entrar?
    ══════════════════════════════════════════ -->
    <div v-if="!negocioId" class="relative z-10 w-full max-w-3xl">
      <div class="text-center mb-8">
        <h1 class="text-2xl sm:text-3xl font-black text-stone-800 tracking-tight">¿A qué negocio vas a entrar?</h1>
        <p class="text-sm text-stone-500 mt-2">Cada negocio tiene sus propios productos, clientes, caja y usuarios.</p>
      </div>

      <div v-if="aviso" class="mb-5 text-sm text-amber-800 bg-amber-50 p-3 rounded-lg border border-amber-200 text-center">
        {{ aviso }}
      </div>

      <div class="grid sm:grid-cols-2 gap-5">
        <button
          v-for="n in tarjetas"
          :key="n.id"
          type="button"
          :disabled="!n.disponible"
          @click="irAlNegocio(n.id)"
          :class="[
            'text-center rounded-3xl p-7 border-2 transition-all duration-300 focus:outline-none focus-visible:ring-4',
            n.disponible ? 'hover:-translate-y-1 cursor-pointer' : 'opacity-60 cursor-not-allowed',
            n.ui.tarjeta.caja
          ]"
        >
          <div v-if="n.ui.logoRedondo" class="w-24 h-24 bg-white rounded-full flex items-center justify-center mx-auto mb-4 border-4 border-brand-tint shadow-sm overflow-hidden">
            <img :src="n.ui.logo" :alt="'Logo ' + n.ui.nombre" class="w-full h-full object-cover" />
          </div>
          <img v-else :src="n.ui.logo" :alt="n.ui.nombre" class="h-24 w-auto max-w-full mx-auto mb-4 object-contain" />

          <h2 :class="['text-xl font-black uppercase tracking-wide', n.ui.tarjeta.titulo, n.ui.logoRedondo ? '' : 'sr-only']">
            {{ n.ui.marca.antes }}<span :class="n.ui.tarjeta.acento">{{ n.ui.marca.acento }}</span>{{ n.ui.marca.despues }}
          </h2>
          <p :class="['text-sm italic mt-1', n.ui.tarjeta.slogan]">{{ n.ui.slogan }}</p>
          <p :class="['text-xs mt-3', n.ui.tarjeta.ciudad]">📍 {{ n.ui.ciudad }}</p>

          <span :class="['mt-5 inline-block rounded-xl px-6 py-2.5 font-bold text-sm', n.ui.tarjeta.boton]">
            {{ n.disponible ? 'Entrar →' : 'Aún no disponible' }}
          </span>
        </button>
      </div>
    </div>

    <!-- ═════════════════════════════════════════
         PASO 2 — Usuario y contraseña
    ══════════════════════════════════════════ -->
    <div v-else class="relative z-10 w-full max-w-md">
      <div class="login-tarjeta bg-login-card rounded-3xl w-full p-8 border border-login-border">

        <div class="text-center mb-8">
          <!-- LOGO -->
          <div v-if="ui.logoRedondo" class="w-24 h-24 bg-white rounded-full flex items-center justify-center mx-auto mb-4 border-4 border-brand-tint shadow-sm overflow-hidden">
            <img
              v-if="hasLogo"
              :src="ui.logo"
              :alt="'Logo ' + ui.nombre"
              @error="handleImageError"
              class="w-full h-full object-cover"
            />
            <span v-else class="text-4xl">{{ ui.icono }}</span>
          </div>
          <img v-else :src="ui.logo" :alt="ui.nombre" class="h-28 w-auto max-w-full mx-auto mb-3 object-contain" />

          <h1 :class="['text-2xl font-black text-login-title uppercase tracking-wide', ui.logoRedondo ? '' : 'sr-only']">
            {{ ui.marca.antes }}<span class="text-brand">{{ ui.marca.acento }}</span>{{ ui.marca.despues }}
          </h1>
          <p class="text-sm text-login-muted italic mt-1">{{ ui.slogan }}</p>
        </div>

        <div v-if="sesionAbierta" class="mb-5 text-xs text-amber-800 bg-amber-50 p-3 rounded-lg border border-amber-200 text-center">
          Ya hay una sesión abierta en {{ nombreSesionAbierta }} en este navegador. Si ingresas aquí, esa sesión se cerrará.
        </div>

        <div v-if="!disponible" class="text-sm text-amber-800 bg-amber-50 p-3 rounded-lg border border-amber-200 text-center">
          {{ ui.nombre }} todavía no está configurado en el servidor. Cuando lo esté, podrás entrar desde aquí.
        </div>

        <form v-else @submit.prevent="handleLogin" class="space-y-5">
          <div>
            <label class="block text-xs font-bold text-login-label uppercase tracking-wide mb-2">Usuario</label>
            <input
              v-model="username"
              type="text"
              required
              autocomplete="username"
              class="w-full px-4 py-3 rounded-xl border border-login-input-border bg-login-input text-login-input-text focus:outline-none focus:border-login-focus focus:ring-2 focus:ring-login-focus/25 transition-colors"
              placeholder="admin"
            />
          </div>

          <div>
            <label class="block text-xs font-bold text-login-label uppercase tracking-wide mb-2">Contraseña</label>
            <input
              v-model="password"
              type="password"
              required
              autocomplete="current-password"
              class="w-full px-4 py-3 rounded-xl border border-login-input-border bg-login-input text-login-input-text focus:outline-none focus:border-login-focus focus:ring-2 focus:ring-login-focus/25 transition-colors"
              placeholder="••••••••"
            />
          </div>

          <div v-if="aviso && !errorMessage" class="text-sm text-amber-800 bg-amber-50 p-3 rounded-lg border border-amber-200 text-center">
            {{ aviso }}
          </div>

          <div v-if="errorMessage" class="text-sm text-red-600 bg-red-50 p-3 rounded-lg border border-red-100 text-center">
            {{ errorMessage }}
          </div>

          <button
            type="submit"
            :disabled="isLoading"
            class="w-full bg-gradient-to-r from-login-btn-from to-login-btn-to text-login-btn-text font-bold py-3 px-4 rounded-xl shadow-lg shadow-brand/20 hover:shadow-xl hover:opacity-90 transition-all disabled:opacity-50 mt-4 active:scale-[0.98]"
          >
            {{ isLoading ? 'Validando...' : 'Ingresar al Sistema' }}
          </button>
        </form>

        <button
          type="button"
          @click="cambiarDeNegocio"
          class="mt-6 w-full text-center text-sm text-login-muted hover:text-login-focus transition-colors"
        >
          ← Cambiar de negocio
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/authStore' // ← store, no service directo
import { useNegocioStore } from '@/stores/negocioStore'
import { NEGOCIOS_UI, NEGOCIO_POR_DEFECTO, esNegocioValido, destinoDeEntrada } from '@/negocios'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const negocioStore = useNegocioStore()

const username = ref('')
const password = ref('')
const isLoading = ref(false)
const errorMessage = ref('')
const hasLogo = ref(true)

const handleImageError = () => { hasLogo.value = false }

// Si llegó aquí porque su sesión venció, se le explica en vez de solo mostrar el login
const aviso = ref('')

// Negocio elegido en esta pantalla. null = todavía no eligió (se muestran las dos tarjetas).
// Elegirlo aquí solo cambia lo que se ve; queda guardado recién cuando inicia sesión.
const enlaceDirecto = () => (esNegocioValido(route.params.negocio) ? route.params.negocio : null)
const ultimoNegocio = () => {
  const id = localStorage.getItem('negocio')
  return esNegocioValido(id) ? id : null
}
const negocioId = ref(enlaceDirecto() || ultimoNegocio())

const ui = computed(() => NEGOCIOS_UI[negocioId.value] || NEGOCIOS_UI[NEGOCIO_POR_DEFECTO])

// La imagen de fondo se carga primero y recién entonces aparece (con un fundido suave),
// para que no salte a pedazos mientras baja.
const fondoListo = ref(false)
watch(
  () => (negocioId.value && ui.value.fondo) || '',
  (url) => {
    fondoListo.value = false
    if (!url) return
    const imagen = new Image()
    imagen.onload = () => { if ((negocioId.value && ui.value.fondo) === url) fondoListo.value = true }
    imagen.src = url
  },
  { immediate: true },
)

// Las dos tarjetas, con su disponibilidad (un negocio sin base de datos configurada no se puede usar)
const tarjetas = computed(() =>
  Object.values(NEGOCIOS_UI).map((n) => ({
    id: n.id,
    ui: n,
    disponible: negocioStore.lista.find((x) => x.id === n.id)?.disponible !== false,
  }))
)
const disponible = computed(() => tarjetas.value.find((t) => t.id === negocioId.value)?.disponible !== false)

// Si ya hay una sesión abierta de OTRO negocio, se avisa que ingresar aquí la reemplaza
const sesionAbierta = computed(() => authStore.isAuthenticated && negocioId.value !== negocioStore.id)
const nombreSesionAbierta = computed(() => NEGOCIOS_UI[negocioStore.id]?.nombre || '')

// Colores, nombre e icono de la pestaña según lo que se esté viendo
watch(negocioId, (id) => negocioStore.aplicarTema(id), { immediate: true })

// El negocio sale del enlace (#/login/bolomarket); sin enlace se muestran las tarjetas
watch(() => route.params.negocio, () => {
  negocioId.value = enlaceDirecto()
  errorMessage.value = ''
})

const irAlNegocio = (id) => router.push({ name: 'login', params: { negocio: id } })
const cambiarDeNegocio = () => router.push({ name: 'login' })

onMounted(() => {
  aviso.value = sessionStorage.getItem('avisoLogin') || ''
  sessionStorage.removeItem('avisoLogin')
  negocioStore.cargarLista()
  // Entró sin enlace pero se acuerda su último negocio: la dirección pasa a ser la de ese negocio,
  // así "Cambiar de negocio" y el botón Atrás se comportan como se espera.
  if (!enlaceDirecto() && negocioId.value) {
    router.replace({ name: 'login', params: { negocio: negocioId.value } })
  }
})

// Al salir del login se vuelve a pintar el negocio de la sesión (o el último usado)
onBeforeUnmount(() => negocioStore.aplicarTema())

const handleLogin = async () => {
  isLoading.value = true
  errorMessage.value = ''

  try {
    // ✅ Llama al store — actualiza Pinia + localStorage
    const result = await authStore.login(username.value, password.value, negocioId.value)

    if (result.success) {
      router.push(destinoDeEntrada(negocioStore.pantallas) || '/')
    } else {
      errorMessage.value = result.message || 'Credenciales incorrectas'
    }
  } catch (error) {
    errorMessage.value = typeof error === 'string' ? error : 'Error al conectar con el servidor'
  } finally {
    isLoading.value = false
  }
}
</script>

<style scoped>
.login-tarjeta {
  box-shadow: var(--login-card-shadow);
}

/* Fondo de agua del ingreso: la imagen a pantalla completa, apagada, con los bordes oscurecidos
   para que el centro (la tarjeta) siga siendo lo que se lee. */
.login-fondo {
  position: absolute;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  background-size: cover;
  background-position: center;
  background-repeat: no-repeat;
  opacity: 0;
  transition: opacity 0.9s ease-out;
}
.login-fondo--lista {
  opacity: 0.26;
}
.login-fondo::after {
  content: '';
  position: absolute;
  inset: 0;
  background: radial-gradient(ellipse at center, rgb(2 4 2 / 0.15) 0%, rgb(2 4 2 / 0.55) 55%, rgb(2 4 2 / 0.92) 100%);
}
@media (prefers-reduced-motion: reduce) {
  .login-fondo {
    transition: none;
  }
}
</style>
