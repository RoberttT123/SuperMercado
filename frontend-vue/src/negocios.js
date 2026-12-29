// Negocios que atiende la app y su identidad visual.
//
// Lo que cada negocio PUEDE HACER (pantallas por rol) lo decide el backend
// (backend-pdf/app/negocios.py) y llega por /negocio/config; aquí solo está lo
// visual: nombre, logo, eslogan. Los colores están en assets/main.css, en el
// bloque html[data-negocio="..."].
import logoCori from '@/assets/logo.png'
import logoBoloMarket from '@/assets/bolomarket-logo.png'
// Fachada de la tienda: se usa como "fondo de agua" muy suave detrás del ingreso (LoginView.vue)
import fondoBoloMarket from '@/assets/bolomarket-fachada.jpg'

export const NEGOCIO_POR_DEFECTO = 'cori'

// Icono de la pestaña de BoloMarket: corona dorada sobre fondo negro
const FAVICON_BOLOMARKET =
  'data:image/svg+xml,' +
  encodeURIComponent(
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">' +
      '<rect width="64" height="64" rx="14" fill="#050A05"/>' +
      '<path d="M12 44 L9 22 L22 31 L32 15 L42 31 L55 22 L52 44 Z" fill="#FCB404"/>' +
      '<rect x="12" y="47" width="40" height="5" rx="2" fill="#FCD45C"/>' +
      '</svg>',
  )

export const NEGOCIOS_UI = {
  cori: {
    id: 'cori',
    nombre: 'Almacén Cori',
    // El nombre partido en tres: la parte del medio se pinta con el color de la marca
    marca: { antes: 'Almacén ', acento: 'Cori', despues: '' },
    slogan: 'Precio, calidad y confianza.',
    ciudad: 'Beni',
    icono: '🛒',
    logo: logoCori,
    logoRedondo: true, // el logo es un círculo; el de BoloMarket es un rótulo horizontal
    favicon: logoCori,
    // Aspecto de su tarjeta en la pantalla de "¿A qué negocio vas a entrar?"
    tarjeta: {
      caja: 'bg-white border-[#FFE0CC] hover:border-[#FF6B2B] shadow-[0_20px_50px_rgba(255,107,43,0.15)] focus-visible:ring-[#FF6B2B]/30',
      titulo: 'text-[#2A1A0A]',
      acento: 'text-[#FF6B2B]',
      slogan: 'text-gray-500',
      ciudad: 'text-gray-400',
      boton: 'bg-gradient-to-r from-[#FF6B2B] to-[#E85510] text-white',
    },
  },
  bolomarket: {
    id: 'bolomarket',
    nombre: 'BoloMarket Licorería',
    marca: { antes: 'Bolo', acento: 'Market', despues: ' Licorería' },
    slogan: 'Buenas bebidas, mejores momentos.',
    ciudad: 'Rurrenabaque',
    icono: '🍾',
    logo: logoBoloMarket,
    logoRedondo: false,
    fondo: fondoBoloMarket, // imagen de fondo de su pantalla de ingreso (los negocios sin "fondo" no llevan)
    favicon: FAVICON_BOLOMARKET,
    tarjeta: {
      caja: 'bg-[#050A05] border-[#1E7A1E] hover:border-[#22E022] shadow-[0_0_50px_rgba(34,224,34,0.18)] focus-visible:ring-[#22E022]/40',
      titulo: 'text-white',
      acento: 'text-[#22E022]',
      slogan: 'text-[#22E022]',
      ciudad: 'text-gray-400',
      boton: 'bg-gradient-to-r from-[#22E022] to-[#14B814] text-[#031003]',
    },
  },
}

export const esNegocioValido = (id) => typeof id === 'string' && Object.prototype.hasOwnProperty.call(NEGOCIOS_UI, id)

// Pantalla a la que se entra al iniciar sesión: la primera de esta lista que el rol pueda ver.
export const ORDEN_DE_ENTRADA = [
  'dashboard',
  'pos',
  'pedidos',
  'clientes',
  'inventario',
  'caja',
  'promociones',
  'reportes',
  'proveedores',
  'historial',
  'pedidos_vendedores',
]

// Pantalla -> nombre de ruta (coinciden salvo el dashboard, que es la ruta "/")
export const RUTA_DE_PANTALLA = {
  dashboard: 'dashboard',
  caja: 'caja',
  pos: 'pos',
  inventario: 'inventario',
  clientes: 'clientes',
  reportes: 'reportes',
  proveedores: 'proveedores',
  historial: 'historial',
  pedidos: 'pedidos',
  pedidos_vendedores: 'pedidos_vendedores',
  promociones: 'promociones',
}

export function destinoDeEntrada(pantallas) {
  const primera = ORDEN_DE_ENTRADA.find((p) => pantallas.includes(p))
  return primera ? { name: RUTA_DE_PANTALLA[primera] } : null
}

// SOLO para sesiones del supermercado abiertas antes de existir dos negocios, y
// únicamente si el servidor no responde al pedir /negocio/config. Es lo mismo
// que decía el router de siempre.
export const PANTALLAS_RESPALDO_CORI = {
  admin: ['dashboard', 'caja', 'pos', 'inventario', 'clientes', 'reportes', 'proveedores', 'historial'],
  cajero: ['dashboard', 'caja', 'pos', 'inventario', 'clientes', 'reportes', 'proveedores'],
  vendedor: ['clientes', 'pedidos'],
}
