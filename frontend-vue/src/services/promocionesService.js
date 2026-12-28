import api from './api';

// Combos y promociones (solo existen en los negocios que las tienen prendidas: BoloMarket).
//
//   Administrador: listar / crear / editar / pausar / borrar
//   Caja (POS):    vigentes (las de hoy) y calcular (el total del carrito con las promociones)
//
// El servidor es quien decide el precio final: el POS solo muestra lo que él calcula.
const promocionesService = {
  async listar() {
    const res = await api.get('/promociones/');
    return res.data; // { instalado, promociones: [...] }
  },
  async crear(datos) {
    const res = await api.post('/promociones/', datos);
    return res.data;
  },
  async editar(id, datos) {
    const res = await api.put(`/promociones/${id}`, datos);
    return res.data;
  },
  async pausarOActivar(id, activa) {
    const res = await api.put(`/promociones/${id}/activa`, { activa });
    return res.data;
  },
  async borrar(id) {
    const res = await api.delete(`/promociones/${id}`);
    return res.data;
  },

  async vigentes() {
    const res = await api.get('/promociones/vigentes');
    return res.data; // { instalado, promociones: [...] }
  },
  // items: [{ nivel_id, cantidad, precio_unitario?, precio_manual? }]  ·  excluidas: [id de promo]
  async calcular(items, excluidas = []) {
    const res = await api.post('/promociones/calcular', { items, excluidas });
    return res.data;
  },

  async reporte(inicio, fin) {
    const res = await api.get('/reportes/promociones', { params: { inicio, fin } });
    return res.data;
  },

  // Buscador de productos para armar una promoción (el mismo que usa el POS)
  async buscarProductos(nombre) {
    const res = await api.get('/inventario/productos/buscar', { params: { nombre } });
    return res.data;
  },
  async buscarPorCodigo(codigo) {
    const res = await api.get('/inventario/productos/buscar', { params: { codigo } });
    return res.data;
  }
};

export default promocionesService;
