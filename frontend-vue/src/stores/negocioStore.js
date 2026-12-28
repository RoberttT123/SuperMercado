import { defineStore } from 'pinia'
import api from '@/services/api'
import { NEGOCIOS_UI, NEGOCIO_POR_DEFECTO, PANTALLAS_RESPALDO_CORI, esNegocioValido } from '@/negocios'

const leerJson = (clave) => {
  try {
    return JSON.parse(localStorage.getItem(clave))
  } catch {
    return null
  }
}

const negocioGuardado = () => {
  const id = localStorage.getItem('negocio')
  return esNegocioValido(id) ? id : NEGOCIO_POR_DEFECTO
}

export const useNegocioStore = defineStore('negocio', {
  state: () => ({
    // Negocio con el que se trabajó la última vez (también sirve para el login)
    id: negocioGuardado(),
    // Lo que manda el servidor: nombre, eslogan, ciudad y pantallas que le tocan al rol
    config: leerJson('negocioConfig'),
    // Negocios para elegir en el login y si están disponibles
    lista: [],
  }),

  getters: {
    ui: (state) => NEGOCIOS_UI[state.id] || NEGOCIOS_UI[NEGOCIO_POR_DEFECTO],
    pantallas: (state) => state.config?.pantallas || [],
  },

  actions: {
    puede(pantalla) {
      return this.pantallas.includes(pantalla)
    },

    // ¿Este negocio tiene prendida una función extra (promociones)? Sin dato del servidor: no.
    funcion(nombre) {
      return !!this.config?.funciones?.[nombre]
    },

    // ¿Este rol tiene permitido hacer algo (cambiar un precio, dar un descuento)?
    // Si el servidor no manda permisos (sesión de antes de existir esto) se deja hacer,
    // como siempre fue; el servidor igual vuelve a revisarlo al cobrar.
    permiso(nombre) {
      const permisos = this.config?.permisos
      return !permisos || permisos[nombre] !== false
    },

    // Pinta la app con los colores, el nombre y el icono de un negocio (por defecto, el actual).
    // Solo cambia lo que se ve: no guarda nada. id = null: pantalla de "elige tu negocio", que no es de ninguno.
    aplicarTema(id = this.id) {
      const raiz = document.documentElement
      const negocio = NEGOCIOS_UI[id]
      if (!negocio) {
        raiz.removeAttribute('data-negocio')
        document.title = 'Elige tu negocio'
        return
      }
      raiz.setAttribute('data-negocio', negocio.id)
      document.title = negocio.nombre
      const icono = document.querySelector("link[rel~='icon']")
      if (icono) {
        icono.type = negocio.favicon.startsWith('data:image/svg') ? 'image/svg+xml' : 'image/png'
        icono.href = negocio.favicon
      }
    },

    elegir(id) {
      if (!esNegocioValido(id)) return
      this.id = id
      localStorage.setItem('negocio', id)
      this.aplicarTema()
    },

    // Al iniciar sesión el servidor manda la configuración del negocio
    guardarSesion(config) {
      if (!config || !esNegocioValido(config.id)) return
      this.config = config
      localStorage.setItem('negocioConfig', JSON.stringify(config))
      this.elegir(config.id)
    },

    // Al cerrar sesión se olvida la configuración, pero se recuerda cuál fue el último negocio
    limpiarSesion() {
      this.config = null
      localStorage.removeItem('negocioConfig')
    },

    async cargarLista() {
      try {
        const { data } = await api.get('/negocio/lista')
        this.lista = data.filter((n) => esNegocioValido(n.id))
      } catch {
        // Si el servidor no responde (o es una versión vieja) se muestran los dos como disponibles
        this.lista = Object.values(NEGOCIOS_UI).map((n) => ({
          id: n.id,
          nombre: n.nombre,
          slogan: n.slogan,
          ciudad: n.ciudad,
          disponible: true,
        }))
      }
    },

    // Pide al servidor las pantallas del negocio de la sesión actual
    async cargarConfig() {
      try {
        const { data } = await api.get('/negocio/config')
        this.guardarSesion(data)
        return true
      } catch {
        return false
      }
    },

    // Último recurso para sesiones viejas del supermercado cuando el servidor no responde
    usarRespaldo(rol) {
      const pantallas = PANTALLAS_RESPALDO_CORI[rol]
      if (this.id !== 'cori' || !pantallas) return false
      this.config = { id: 'cori', nombre: NEGOCIOS_UI.cori.nombre, slogan: NEGOCIOS_UI.cori.slogan, ciudad: NEGOCIOS_UI.cori.ciudad, pantallas }
      return true
    },
  },
})
