import api from './api'
import pedidosService from './pedidosService'

// «Pedidos» de la caja: el admin y el cajero MIRAN lo que toman los vendedores (solo lectura).
// El vendedor sigue usando pedidosService, que no cambió.
const pedidosVendedoresService = {
  // Los pedidos que esperan entrega + la suma de productos contra el stock + los vendedores
  async getPendientes(vendedor = null) {
    const params = vendedor ? { vendedor } : {}
    const res = await api.get('/pedidos-vendedores/pendientes', { params })
    return res.data
  },

  // Los últimos 100 pedidos de todos los vendedores (estado: todos | entregado | cancelado | pendiente)
  async getHistorial(estado = 'todos', vendedor = null) {
    const params = { estado }
    if (vendedor) params.vendedor = vendedor
    const res = await api.get('/pedidos-vendedores/historial', { params })
    return res.data
  },

  // Cuántos esperan (para el numerito rojo del menú)
  async getConteo() {
    const res = await api.get('/pedidos-vendedores/conteo')
    return res.data.pendientes
  },

  // La hoja del pedido en PDF (para imprimirla y preparar el pedido)
  async descargarHoja(pedido) {
    try {
      const res = await api.get(`/pedidos-vendedores/${pedido.id}/pdf`, { responseType: 'blob' })
      pedidosService._abrirPDF(res.data, `pedido_${pedido.numero || pedido.id}.pdf`)
    } catch (error) {
      console.error('Error al generar la hoja del pedido:', error)
      alert('Hubo un problema al generar el PDF.')
    }
  },
}

export default pedidosVendedoresService
