import { createApp } from 'vue'
import { createPinia } from 'pinia'

import App from './App.vue'
import router from './router'
import { useNegocioStore } from '@/stores/negocioStore'

// Importa tus estilos globales (donde tienes configurado Tailwind)
import './assets/main.css' 

const app = createApp(App)

// Pinia permite gestionar el estado global (ej: datos de sesión, carrito, estado de caja)
app.use(createPinia())

// Colores, nombre y icono del negocio con el que se trabajó la última vez
// (el login puede cambiarlos). Va antes de mostrar nada para que no parpadee.
useNegocioStore().aplicarTema(localStorage.getItem('token') || localStorage.getItem('negocio') ? undefined : null)

// Vue Router para la navegación entre vistas
app.use(router)

app.mount('#app')