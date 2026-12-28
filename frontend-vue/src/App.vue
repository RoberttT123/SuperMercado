<template>
  <div class="flex h-screen">
    <!-- Ocultar Sidebar en login -->
    <Sidebar v-if="mostrarSidebar" />

    <main
      class="flex-1 overflow-y-auto"
      :class="esVendedor && mostrarSidebar ? 'pt-10' : ''"
    >
      <router-view />
    </main>
  </div>
</template>

<script setup>
import { computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/authStore'
import { useNegocioStore } from '@/stores/negocioStore'
import Sidebar from '@/components/Sidebar.vue'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const negocioStore = useNegocioStore()

// Solo el vendedor usa el menú flotante (botón ☰ fijo arriba a la izquierda);
// el espacio extra es para que ese botón no tape el título. Admin y cajero
// tienen el menú lateral fijo y no lo necesitan.
const esVendedor = computed(() => authStore.user?.role === 'vendedor')

// Oculta el Sidebar únicamente en la página de login (/login o /login/<negocio>).
// Al abrir la app, antes de que termine la primera navegación, la ruta aún no tiene nombre:
// sin sesión eso es el login, así que no se muestra el menú (evita un pedido de caja sin token).
const mostrarSidebar = computed(() => {
  if (route.name === 'login') return false
  return !!route.name || authStore.isAuthenticated
})

// Al abrir el sistema con una sesión guardada se vuelve a pedir, sin que se note, qué pantallas
// le tocan a su rol: si cambiaron los permisos en el servidor, el menú se actualiza sin tener
// que cerrar sesión. Si el servidor no responde se sigue con lo que ya estaba guardado.
onMounted(async () => {
  await router.isReady()
  if (authStore.isAuthenticated && route.name !== 'login') negocioStore.cargarConfig()
})
</script>