import { defineStore } from 'pinia'
import pedidosVendedoresService from '@/services/pedidosVendedoresService'

// Cuántos pedidos de vendedores esperan entrega. Lo comparten el menú (numerito rojo)
// y la pantalla «Pedidos» de la caja, para que siempre muestren el mismo número.
export const usePedidosVendedoresStore = defineStore('pedidosVendedores', {
  state: () => ({
    pendientes: 0,
  }),

  actions: {
    // Si el servidor no responde se queda el número anterior: el numerito solo es un aviso
    async actualizarConteo() {
      try {
        this.pendientes = await pedidosVendedoresService.getConteo()
      } catch {
        /* sin conteo no pasa nada */
      }
    },

    fijarConteo(n) {
      if (Number.isFinite(n)) this.pendientes = n
    },
  },
})
