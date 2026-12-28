<template>
  <div class="p-8 pl-10 max-w-full">
    <div class="mb-6 flex justify-between items-end border-b border-brand-soft pb-4">
      <div>
        <h1 class="text-3xl font-black text-brand mb-1">📊 Reportes y Analítica</h1>
        <p class="text-gray-500 text-sm">Analítica de ventas, compras, ganancias y productos más vendidos.</p>
      </div>
    </div>

    <div class="bg-white rounded-2xl p-4 shadow-sm border border-brand-soft mb-6 flex flex-wrap gap-4 items-end">
      <div class="w-64">
        <label class="block text-sm font-bold text-gray-700 mb-1">📅 Período</label>
        <select 
          v-model="periodo" 
          @change="manejarCambioPeriodo"
          class="w-full px-4 py-2 rounded-lg border border-gray-200 focus:outline-none focus:border-brand"
        >
          <option value="Hoy">Hoy</option>
          <option value="Ayer">Ayer</option>
          <option value="Últimos 7 días">Últimos 7 días</option>
          <option value="Últimos 30 días">Últimos 30 días</option>
          <option value="Este mes">Este mes</option>
          <option value="Rango personalizado">Rango personalizado</option>
        </select>
      </div>

      <div v-if="periodo === 'Rango personalizado'" class="flex gap-4">
        <div>
          <label class="block text-sm font-bold text-gray-700 mb-1">Desde</label>
          <input type="date" v-model="fechaDesde" class="px-4 py-2 rounded-lg border border-gray-200 focus:outline-none focus:border-brand">
        </div>
        <div>
          <label class="block text-sm font-bold text-gray-700 mb-1">Hasta</label>
          <input type="date" v-model="fechaHasta" class="px-4 py-2 rounded-lg border border-gray-200 focus:outline-none focus:border-brand">
        </div>
      </div>

      <div class="ml-auto flex gap-3">
        <button 
          @click="exportarExcel"
          :disabled="exportando"
          class="bg-green-600 hover:bg-green-700 disabled:opacity-50 text-white font-bold py-2 px-6 rounded-lg transition-colors flex items-center gap-2"
        >
          {{ exportando ? '⏳ Generando...' : '📊 Importar Excel' }}
        </button>
        <button 
          @click="cargarDatosReportes"
          :disabled="cargando"
          class="bg-gray-100 hover:bg-gray-200 disabled:opacity-50 text-gray-700 font-bold py-2 px-6 rounded-lg transition-colors"
        >
          {{ cargando ? '🔄 Cargando...' : '🔄 Actualizar' }}
        </button>
      </div>
    </div>

    <div v-if="cargando && ventas.length === 0" class="text-center py-12 text-gray-500 font-medium">
      Cargando información desde el servidor...
    </div>

    <div v-else>
      <h2 class="text-lg font-bold text-gray-700 mb-3">📈 Resumen del período</h2>
      <div class="grid grid-cols-1 md:grid-cols-4 gap-4 mb-6">
        <div class="bg-white rounded-xl p-4 border border-brand-soft shadow-sm">
          <div class="text-sm font-bold text-gray-400 uppercase">🧾 Transacciones</div>
          <div class="text-3xl font-black text-brand mt-1">{{ kpis.transacciones }}</div>
        </div>
        <div class="bg-white rounded-xl p-4 border border-brand-soft shadow-sm">
          <div class="text-sm font-bold text-gray-400 uppercase">💰 Ingresos</div>
          <div class="text-3xl font-black text-brand mt-1">Bs. {{ kpis.ingresos.toFixed(2) }}</div>
        </div>
        <div class="bg-white rounded-xl p-4 border border-brand-soft shadow-sm">
          <div class="text-sm font-bold text-gray-400 uppercase">🏷️ Descuentos</div>
          <div class="text-3xl font-black text-brand mt-1">Bs. {{ kpis.descuentos.toFixed(2) }}</div>
        </div>
        <div class="bg-white rounded-xl p-4 border border-brand-soft shadow-sm">
          <div class="text-sm font-bold text-gray-400 uppercase">🎫 Ticket Promedio</div>
          <div class="text-3xl font-black text-brand mt-1">Bs. {{ kpis.ticketPromedio.toFixed(2) }}</div>
        </div>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
        <div class="bg-brand-bg border-2 border-brand rounded-2xl p-6 shadow-sm flex flex-col justify-center items-center text-center">
          <div class="text-sm font-black text-brand-dark uppercase tracking-widest mb-2">Ganancia Neta del Período</div>
          <div class="text-4xl font-black text-ink">Bs. {{ kpis.gananciaNeta.toFixed(2) }}</div>
        </div>
        
        <div class="md:col-span-2 bg-white rounded-2xl p-6 border border-brand-soft shadow-sm">
          <h3 class="text-md font-bold text-gray-700 mb-4">💳 Ingresos por método de pago</h3>
          <div class="grid grid-cols-3 gap-4">
            <div class="p-4 bg-gray-50 rounded-xl border border-gray-100">
              <div class="text-xs text-gray-500 font-bold uppercase mb-1">💵 Efectivo</div>
              <div class="text-xl font-bold text-gray-800">Bs. {{ kpis.pagos.efectivo.toFixed(2) }}</div>
            </div>
            <div class="p-4 bg-gray-50 rounded-xl border border-gray-100">
              <div class="text-xs text-gray-500 font-bold uppercase mb-1">📱 QR / Transf.</div>
              <div class="text-xl font-bold text-gray-800">Bs. {{ kpis.pagos.qr.toFixed(2) }}</div>
            </div>
            <div class="p-4 bg-gray-50 rounded-xl border border-gray-100">
              <div class="text-xs text-gray-500 font-bold uppercase mb-1">💳 Tarjeta</div>
              <div class="text-xl font-bold text-gray-800">Bs. {{ kpis.pagos.tarjeta.toFixed(2) }}</div>
            </div>
          </div>
        </div>
      </div>

      <div class="mb-4 flex border-b border-gray-200 overflow-x-auto">
        <button @click="activeTab = 'ventas'" :class="['whitespace-nowrap py-3 px-6 font-bold text-sm transition-colors', activeTab === 'ventas' ? 'text-brand border-b-2 border-brand' : 'text-gray-500 hover:text-gray-700']">
          📋 Historial de Ventas
        </button>
        <button @click="activeTab = 'top'" :class="['whitespace-nowrap py-3 px-6 font-bold text-sm transition-colors', activeTab === 'top' ? 'text-brand border-b-2 border-brand' : 'text-gray-500 hover:text-gray-700']">
          🏆 Top Productos
        </button>
        <button @click="activeTab = 'stock'" :class="['whitespace-nowrap py-3 px-6 font-bold text-sm transition-colors', activeTab === 'stock' ? 'text-brand border-b-2 border-brand' : 'text-gray-500 hover:text-gray-700']">
          ⚠️ Stock Crítico
        </button>
        <button @click="activeTab = 'compras'" :class="['whitespace-nowrap py-3 px-6 font-bold text-sm transition-colors', activeTab === 'compras' ? 'text-brand border-b-2 border-brand' : 'text-gray-500 hover:text-gray-700']">
          🏭 Compras a Proveedores
        </button>
        <button v-if="usaPromos" @click="activeTab = 'promos'" :class="['whitespace-nowrap py-3 px-6 font-bold text-sm transition-colors', activeTab === 'promos' ? 'text-brand border-b-2 border-brand' : 'text-gray-500 hover:text-gray-700']">
          🎁 Promociones
        </button>
      </div>

      <div class="bg-white rounded-2xl p-6 border border-brand-soft shadow-sm mb-10">
        
        <div v-if="activeTab === 'ventas'">
          <div class="grid grid-cols-1 lg:grid-cols-4 gap-6">
            <div class="lg:col-span-3 overflow-x-auto">
              <table class="w-full text-left border-collapse text-sm">
                <thead>
                  <tr class="border-b-2 border-gray-100 text-sm text-gray-500">
                    <th class="pb-2">Nº Venta</th>
                    <th class="pb-2">Fecha</th>
                    <th class="pb-2">Cliente</th>
                    <th class="pb-2">Método</th>
                    <th class="pb-2">Descuento</th>
                    <th class="pb-2">Total</th>
                    <th class="pb-2" title="Lo que costó comprar lo que se vendió (según la compra de la que salió cada producto)">Costo compra</th>
                    <th class="pb-2">Estado</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-gray-100">
                  <tr v-if="ventas.length === 0">
                    <td colspan="8" class="py-4 text-center text-gray-400 text-sm">No se encontraron ventas en este período.</td>
                  </tr>
                  <tr 
                    v-for="v in ventas" 
                    :key="v.id" 
                    @click="cargarDetalleVentaReal(v)" 
                    class="hover:bg-brand-tint cursor-pointer transition-colors" 
                    :class="{'bg-brand-tint': ventaSeleccionada?.id === v.id}"
                  >
                    <td class="py-3 font-bold text-brand">{{ v.numero_venta }}</td>
                    <td class="py-3 text-sm">{{ diaBolivia(v.fecha) }}</td>
                    <td class="py-3 text-sm" data-testid="celda-cliente">
                      <span :class="v.cliente_nombre ? '' : 'text-gray-400 italic'">{{ v.cliente_nombre || 'Sin cliente' }}</span>
                      <span v-if="v.es_credito" class="ml-1 text-[10px] bg-red-100 text-red-600 px-1.5 py-0.5 rounded-full font-bold">CRÉDITO</span>
                    </td>
                    <td class="py-3 text-sm capitalize">{{ v.es_credito ? 'Crédito' : v.metodo_pago }}</td>
                    <td class="py-3 text-sm">Bs. {{ (v.descuento || 0).toFixed(2) }}</td>
                    <td class="py-3 font-bold">Bs. {{ v.total.toFixed(2) }}</td>
                    <td class="py-3 text-sm text-amber-800" data-testid="celda-costo">Bs. {{ (v.costo_total || 0).toFixed(2) }}</td>
                    <td class="py-3 text-sm">
                      <span v-if="v.estado === 'completada'" class="text-green-600 bg-green-50 px-2 py-1 rounded">✅ Completada</span>
                      <span v-else class="text-red-600 bg-red-50 px-2 py-1 rounded">❌ Anulada</span>
                    </td>
                  </tr>
                </tbody>
              </table>
              <p class="text-xs text-gray-400 mt-2">{{ ventas.length }} venta(s) en el período.</p>
            </div>

            <div class="lg:col-span-1 bg-gray-50 p-4 rounded-xl border border-gray-200 h-fit">
              <h3 class="font-bold text-gray-700 mb-4">Acciones</h3>
              
              <div v-if="!ventaSeleccionada" class="text-sm text-gray-500 text-center py-8">
                Haz clic en una venta de la tabla para ver sus detalles.
              </div>
              
              <div v-else>
                <div class="text-sm font-bold mb-2">Venta: {{ ventaSeleccionada.numero_venta }}</div>
                <div class="text-xs text-gray-600 mb-2">
                  Cliente: {{ ventaSeleccionada.cliente_nombre || 'Sin cliente' }}
                  <span v-if="ventaSeleccionada.es_credito" class="ml-1 text-[10px] bg-red-100 text-red-600 px-1.5 py-0.5 rounded-full font-bold">
                    A CRÉDITO
                  </span>
                </div>
                <div v-if="ventaSeleccionada.es_credito" class="text-xs bg-yellow-50 border border-yellow-200 rounded-lg p-2 mb-4">
                  Pagó ahora: <strong>Bs. {{ (ventaSeleccionada.monto_recibido || 0).toFixed(2) }}</strong>
                  · Quedó a crédito: <strong class="text-red-600">Bs. {{ Math.max(0, ventaSeleccionada.total - (ventaSeleccionada.monto_recibido || 0)).toFixed(2) }}</strong>
                </div>
                
                <div class="space-y-2 mb-4 max-h-[26rem] overflow-y-auto">
                  <div v-for="(item, idx) in ventaSeleccionada.items" :key="idx" class="bg-white p-2 border border-gray-200 rounded text-xs">
                    <div class="flex justify-between gap-2">
                      <div>
                        <span class="font-bold">{{ item.cantidad }}x</span> {{ item.nombre }}
                        <span v-if="item.nivel" class="text-gray-400 capitalize">({{ item.nivel }})</span>
                      </div>
                      <div class="font-bold whitespace-nowrap">Bs. {{ Number(item.subtotal ?? item.cantidad * item.precio).toFixed(2) }}</div>
                    </div>
                    <!-- a qué precio se compró lo que se vendió en esta línea (una venta puede salir de varias compras) -->
                    <div class="text-[11px] text-amber-800 mt-0.5" data-testid="precio-compra-item">
                      Compra: Bs. {{ Number(item.precio_compra || 0).toFixed(2) }} c/u
                      <span v-if="item.fecha_compra" class="text-gray-500">· comprado el {{ formatoDia(item.fecha_compra) }}</span>
                    </div>
                    <div v-if="item.promocion" class="text-[10px] text-amber-700 font-bold">
                      🎁 {{ item.es_regalo ? 'Regalo · ' : '' }}{{ item.promocion }}
                    </div>
                  </div>
                </div>
                <div class="text-xs flex justify-between bg-amber-50 border border-amber-200 rounded-lg p-2 mb-4" data-testid="costo-venta">
                  <span class="font-bold text-amber-900">Costo de compra de lo vendido</span>
                  <span class="font-bold text-amber-900">Bs. {{ costoDeLaVenta(ventaSeleccionada).toFixed(2) }}</span>
                </div>
                
                <button 
                  @click="descargarFacturaPDF(ventaSeleccionada.id)"
                  :disabled="descargandoPdf"
                  class="w-full bg-brand hover:bg-brand-dark disabled:opacity-50 text-white font-bold py-2 rounded-lg transition-colors text-sm flex items-center justify-center gap-2"
                >{{ descargandoPdf ? '⏳ Generando...' : '📥 Descargar PDF (con precios de compra)' }}
                </button>
              </div>
            </div>
          </div>
        </div>

        <div v-if="activeTab === 'top'">
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse">
              <thead>
                <tr class="border-b-2 border-gray-100 text-sm text-gray-500">
                  <th class="pb-2">Código</th>
                  <th class="pb-2">Producto</th>
                  <th class="pb-2 text-center">Unidades</th>
                  <th class="pb-2 text-right">Ingresos</th>
                  <th class="pb-2 text-right">Costo compra</th>
                  <th class="pb-2 text-right">Ganancia</th>
                  <th class="pb-2 w-1/3 pl-4">Proporción (Unidades)</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-gray-100">
                <tr v-if="topProductos.length === 0">
                  <td colspan="7" class="py-4 text-center text-gray-400 text-sm">No hay registros de productos vendidos en este período.</td>
                </tr>
                <tr v-for="p in topProductos" :key="p.codigo" class="hover:bg-gray-50">
                  <td class="py-3 text-sm text-gray-500">{{ p.codigo }}</td>
                  <td class="py-3 font-medium">{{ p.nombre }}</td>
                  <td class="py-3 text-center font-bold">{{ p.unidades }}</td>
                  <td class="py-3 text-right">Bs. {{ p.ingresos.toFixed(2) }}</td>
                  <td class="py-3 text-right text-amber-800">Bs. {{ (p.costo || 0).toFixed(2) }}</td>
                  <td class="py-3 text-right font-bold text-green-600">Bs. {{ p.ganancia.toFixed(2) }}</td>
                  <td class="py-3 pl-4">
                    <div class="w-full bg-gray-200 rounded-full h-2.5">
                      <div class="bg-brand h-2.5 rounded-full" :style="{ width: `${(p.unidades / maxUnidades) * 100}%` }"></div>
                    </div>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <div v-if="activeTab === 'stock'">
          <div v-if="stockCritico.length === 0" class="bg-green-50 text-green-700 p-4 rounded-lg font-bold text-center border border-green-200">
            ✅ Todos los niveles tienen stock suficiente.
          </div>
          
          <div v-else>
            <div class="bg-red-50 text-red-700 p-3 rounded-lg font-bold mb-4 border border-red-200 text-sm">
              ⚠️ {{ stockCritico.length }} nivel(es) necesitan reposición urgente.
            </div>
            <div class="overflow-x-auto">
              <table class="w-full text-left border-collapse">
                <thead>
                  <tr class="border-b-2 border-gray-100 text-sm text-gray-500">
                    <th class="pb-2">Código</th>
                    <th class="pb-2">Nombre</th>
                    <th class="pb-2 text-center">Nivel</th>
                    <th class="pb-2">Categoría</th>
                    <th class="pb-2 text-center">Stock Actual</th>
                    <th class="pb-2 text-center">Mínimo</th>
                    <th class="pb-2 text-center">Faltante</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-gray-100">
                  <tr v-for="(s, idx) in stockCritico" :key="idx" class="hover:bg-red-50/50">
                    <td class="py-3 text-sm text-gray-500">{{ s.codigo }}</td>
                    <td class="py-3 font-medium">{{ s.nombre }}</td>
                    <td class="py-3 text-center text-sm font-bold capitalize">{{ s.nivel }}</td>
                    <td class="py-3 text-sm">{{ s.categoria }}</td>
                    <td class="py-3 text-center font-black text-red-600">{{ s.stock }}</td>
                    <td class="py-3 text-center text-gray-500">{{ s.minimo }}</td>
                    <td class="py-3 text-center font-bold text-orange-600">{{ s.faltante }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>

        <div v-if="activeTab === 'compras'">
          <div class="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6">
            <div class="bg-white rounded-xl p-4 border border-brand-soft shadow-sm">
              <div class="text-sm font-bold text-gray-400 uppercase">🏭 Compras realizadas</div>
              <div class="text-3xl font-black text-brand mt-1">{{ kpisCompras.totalCompras }}</div>
            </div>
            <div class="bg-white rounded-xl p-4 border border-brand-soft shadow-sm">
              <div class="text-sm font-bold text-gray-400 uppercase">💸 Total gastado</div>
              <div class="text-3xl font-black text-brand mt-1">Bs. {{ kpisCompras.totalGastado.toFixed(2) }}</div>
            </div>
          </div>

          <div class="grid grid-cols-1 lg:grid-cols-4 gap-6">
            <div class="lg:col-span-3 overflow-x-auto">
              <table class="w-full text-left border-collapse">
                <thead>
                  <tr class="border-b-2 border-gray-100 text-sm text-gray-500">
                    <th class="pb-2">N° Compra</th>
                    <th class="pb-2">Proveedor</th>
                    <th class="pb-2">Fecha</th>
                    <th class="pb-2">Total</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-gray-100">
                  <tr v-if="compras.length === 0">
                    <td colspan="4" class="py-4 text-center text-gray-400 text-sm">No se registraron compras en este período.</td>
                  </tr>
                  <tr v-for="c in compras" :key="c.id"
                    @click="cargarDetalleCompraReal(c)"
                    class="hover:bg-brand-tint cursor-pointer transition-colors"
                    :class="{'bg-brand-tint': compraSeleccionada?.id === c.id}">
                    <td class="py-3 font-bold text-brand">{{ c.numero_compra }}</td>
                    <td class="py-3 text-sm">{{ c.proveedor_nombre }}</td>
                    <td class="py-3 text-sm">{{ diaBolivia(c.fecha) }}</td>
                    <td class="py-3 font-bold">Bs. {{ c.total.toFixed(2) }}</td>
                  </tr>
                </tbody>
              </table>
              <p class="text-xs text-gray-400 mt-2">{{ compras.length }} compra(s) en el período.</p>
            </div>

            <div class="lg:col-span-1 bg-gray-50 p-4 rounded-xl border border-gray-200 h-fit">
              <h3 class="font-bold text-gray-700 mb-4">Detalle</h3>
              <div v-if="!compraSeleccionada" class="text-sm text-gray-500 text-center py-8">
                Haz clic en una compra de la tabla para ver qué se compró.
              </div>
              <div v-else>
                <div class="text-sm font-bold mb-2">Compra: {{ compraSeleccionada.numero_compra }}</div>
                <div class="text-xs text-gray-600 mb-4">Proveedor: {{ compraSeleccionada.proveedor_nombre }}</div>
                <div class="space-y-2 max-h-72 overflow-y-auto">
                  <div v-for="(item, idx) in compraSeleccionada.items" :key="idx"
                    class="bg-white p-2 border border-gray-200 rounded text-xs">
                    <div class="flex justify-between">
                      <div>
                        <span class="font-bold">{{ item.cantidad }}x</span> {{ item.nombre }}
                        <span class="text-gray-400 capitalize">({{ item.nivel }})</span>
                      </div>
                      <div class="font-bold">Bs. {{ item.subtotal.toFixed(2) }}</div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- Promociones: cuánto se vendió con ellas y cuánto costaron -->
        <div v-if="usaPromos && activeTab === 'promos'" data-testid="reporte-promos">
          <div v-if="!reportePromos" class="text-center py-8 text-gray-400 text-sm">
            {{ errorPromos || 'Cargando...' }}
          </div>

          <div v-else-if="reportePromos.instalado === false"
            class="bg-amber-50 border border-amber-300 text-amber-900 rounded-xl p-4 text-sm">
            ⚠️ Las promociones todavía no están instaladas en la base de datos de este negocio
            (falta ejecutar <code class="bg-amber-100 px-1 rounded">backend-pdf/sql/promociones.sql</code> en Supabase).
          </div>

          <template v-else>
            <div class="grid grid-cols-1 md:grid-cols-4 gap-4 mb-6">
              <div class="bg-white rounded-xl p-4 border border-brand-soft shadow-sm">
                <div class="text-sm font-bold text-gray-400 uppercase">🧾 Ventas con promo</div>
                <div class="text-3xl font-black text-brand mt-1">
                  {{ reportePromos.resumen.ventas_con_promo }}
                  <span class="text-base font-bold text-gray-400">de {{ reportePromos.resumen.ventas_totales }}</span>
                </div>
              </div>
              <div class="bg-white rounded-xl p-4 border border-brand-soft shadow-sm">
                <div class="text-sm font-bold text-gray-400 uppercase">🙌 Ahorro de clientes</div>
                <div class="text-3xl font-black text-brand mt-1">Bs. {{ reportePromos.resumen.ahorro_clientes.toFixed(2) }}</div>
                <div class="text-xs text-gray-400 mt-1">
                  Descuentos Bs. {{ reportePromos.resumen.descuentos.toFixed(2) }} + regalos Bs. {{ reportePromos.resumen.regalos_valor.toFixed(2) }}
                </div>
              </div>
              <div class="bg-white rounded-xl p-4 border border-brand-soft shadow-sm">
                <div class="text-sm font-bold text-gray-400 uppercase">🎁 Regalos entregados</div>
                <div class="text-3xl font-black text-brand mt-1">{{ reportePromos.resumen.regalos_unidades }} <span class="text-base font-bold text-gray-400">unid.</span></div>
                <div class="text-xs text-gray-400 mt-1">Te costaron Bs. {{ reportePromos.resumen.regalos_costo.toFixed(2) }}</div>
              </div>
              <div class="bg-brand-bg border-2 border-brand rounded-xl p-4 shadow-sm">
                <div class="text-sm font-black text-brand-dark uppercase">💰 Ganancia con promos</div>
                <div class="text-3xl font-black text-ink mt-1">Bs. {{ reportePromos.resumen.ganancia.toFixed(2) }}</div>
                <div class="text-xs text-gray-500 mt-1">Vendido Bs. {{ reportePromos.resumen.vendido.toFixed(2) }} menos el costo de todo lo entregado</div>
              </div>
            </div>

            <div class="overflow-x-auto">
              <table class="w-full text-left border-collapse">
                <thead>
                  <tr class="border-b-2 border-gray-100 text-sm text-gray-500">
                    <th class="pb-2">Promoción</th>
                    <th class="pb-2 text-center">Ventas</th>
                    <th class="pb-2 text-center">Unidades</th>
                    <th class="pb-2 text-right">Descuento</th>
                    <th class="pb-2 text-center">Regalos</th>
                    <th class="pb-2 text-right">Costo regalos</th>
                    <th class="pb-2 text-right">Ahorro cliente</th>
                    <th class="pb-2 text-right">Ganancia</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-gray-100">
                  <tr v-if="reportePromos.promociones.length === 0">
                    <td colspan="8" class="py-4 text-center text-gray-400 text-sm">Ninguna venta de este período usó promociones.</td>
                  </tr>
                  <tr v-for="p in reportePromos.promociones" :key="p.promocion_id ?? p.nombre" class="hover:bg-gray-50">
                    <td class="py-3 font-medium">
                      {{ p.nombre }}
                      <span v-if="p.eliminada" class="ml-1 text-[10px] bg-gray-100 text-gray-500 px-1.5 py-0.5 rounded-full font-bold">ELIMINADA</span>
                    </td>
                    <td class="py-3 text-center font-bold">{{ p.ventas }}</td>
                    <td class="py-3 text-center">{{ p.unidades }}</td>
                    <td class="py-3 text-right">Bs. {{ p.descuento.toFixed(2) }}</td>
                    <td class="py-3 text-center">{{ p.regalos_unidades }}</td>
                    <td class="py-3 text-right text-red-600">Bs. {{ p.regalos_costo.toFixed(2) }}</td>
                    <td class="py-3 text-right">Bs. {{ p.ahorro_clientes.toFixed(2) }}</td>
                    <td class="py-3 text-right font-bold" :class="p.ganancia >= 0 ? 'text-green-600' : 'text-red-600'">Bs. {{ p.ganancia.toFixed(2) }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <p class="text-xs text-gray-400 mt-3">
              La ganancia de cada promoción es lo que se vendió con ella menos el costo de todo lo que se entregó (los regalos también cuentan como costo).
            </p>
          </template>
        </div>

      </div>
    </div>
  </div>
</template>

<script setup>
import { diaBolivia, formatoDia } from '@/lib/fechas'
import { ref, computed, onMounted } from 'vue'
import { useAuthStore } from '@/stores/authStore'
import { useNegocioStore } from '@/stores/negocioStore'
import reportesService from '@/services/reportesService'
import ventasService from '@/services/ventasService'
import promocionesService from '@/services/promocionesService'
import api from '@/services/api'

const authStore = useAuthStore()
const negocioStore = useNegocioStore()

// Solo los negocios con promociones muestran su pestaña
const usaPromos = computed(() => negocioStore.funcion('promociones'))
const reportePromos = ref(null)
const errorPromos = ref('')

const periodo = ref('Hoy')
const fechaDesde = ref('')
const fechaHasta = ref('')
const activeTab = ref('ventas')
const ventaSeleccionada = ref(null)
const cargando = ref(false)
const descargandoPdf = ref(false)
const exportando = ref(false)

const kpis = ref({
  transacciones: 0,
  ingresos: 0,
  descuentos: 0,
  ticketPromedio: 0,
  gananciaNeta: 0,
  pagos: { efectivo: 0, qr: 0, tarjeta: 0 }
})

const ventas = ref([])
const topProductos = ref([])
const stockCritico = ref([])

const compras = ref([])
const compraSeleccionada = ref(null)
const kpisCompras = ref({ totalCompras: 0, totalGastado: 0 })

const formatearFecha = (fecha) => {
  return diaBolivia(fecha)
}

const calcularFechasPorPeriodo = () => {
  const hoy = new Date()
  let desde = new Date()
  let hasta = new Date()

  switch (periodo.value) {
    case 'Hoy':
      break
    case 'Ayer':
      desde.setDate(hoy.getDate() - 1)
      hasta.setDate(hoy.getDate() - 1)
      break
    case 'Últimos 7 días':
      desde.setDate(hoy.getDate() - 7)
      break
    case 'Últimos 30 días':
      desde.setDate(hoy.getDate() - 30)
      break
    case 'Este mes':
      desde = new Date(hoy.getFullYear(), hoy.getMonth(), 1)
      break
    case 'Rango personalizado':
      return { 
        inicio: fechaDesde.value, 
        fin: fechaHasta.value 
      }
  }

  fechaDesde.value = formatearFecha(desde)
  fechaHasta.value = formatearFecha(hasta)

  return { inicio: fechaDesde.value, fin: fechaHasta.value }
}

const manejarCambioPeriodo = () => {
  if (periodo.value !== 'Rango personalizado') {
    cargarDatosReportes()
  }
}

const cargarDatosReportes = async () => {
  cargando.value = true
  ventaSeleccionada.value = null
  compraSeleccionada.value = null
  
  const { inicio, fin } = calcularFechasPorPeriodo()

  try {
    const [resumenVentas, listaVentas, productosMasVendidos, reporteStock, rentabilidad, listaCompras, resumenCompras] = await Promise.all([
      ventasService.getResumenVentas(inicio, fin),
      ventasService.getVentasPorRango(inicio, fin),
      ventasService.getProductosMasVendidos(inicio, fin),
      reportesService.getStockCriticoReporte(),
      reportesService.getReporteRentabilidad(inicio, fin).catch(() => ({ ganancia_neta: 0 })),
      reportesService.getComprasLista(inicio, fin),
      reportesService.getComprasResumen(inicio, fin)
    ])

    kpis.value = {
      transacciones: resumenVentas.total_transacciones || 0,
      ingresos: resumenVentas.ingresos_totales || 0,
      descuentos: resumenVentas.descuentos || 0,
      ticketPromedio: resumenVentas.ticket_promedio || 0,
      gananciaNeta: rentabilidad.ganancia_neta || 0,
      pagos: {
        efectivo: resumenVentas.efectivo || 0,
        qr: resumenVentas.qr || 0,
        tarjeta: resumenVentas.tarjeta || 0
      }
    }

    ventas.value = listaVentas
    topProductos.value = productosMasVendidos
    stockCritico.value = reporteStock

    compras.value = listaCompras
    kpisCompras.value = {
      totalCompras: resumenCompras.total_compras || 0,
      totalGastado: resumenCompras.total_gastado || 0
    }

    if (usaPromos.value) {
      reportePromos.value = null
      errorPromos.value = ''
      try {
        reportePromos.value = await promocionesService.reporte(inicio, fin)
      } catch (e) {
        errorPromos.value = e.response?.data?.detail || 'No se pudo cargar el reporte de promociones.'
      }
    }

  } catch (error) {
    console.error("Error al conectar con la API de Reportes:", error)
  } finally {
    cargando.value = false
  }
}

// Lo que costó comprar lo que se vendió en esta venta (suma del costo de cada línea)
const costoDeLaVenta = (venta) =>
  Math.round((venta.items || []).reduce((acc, i) => acc + Number(i.costo_total ?? (i.precio_compra || 0) * i.cantidad), 0) * 100) / 100

const cargarDetalleVentaReal = async (venta) => {
  try {
    const itemsDetalle = await ventasService.getDetalleVenta(venta.id)
    ventaSeleccionada.value = {
      ...venta,
      items: itemsDetalle
    }
  } catch (error) {
    console.error("Error al consultar el detalle de venta:", error)
  }
}

const cargarDetalleCompraReal = async (compra) => {
  try {
    const items = await reportesService.getDetalleCompra(compra.id)
    compraSeleccionada.value = { ...compra, items }
  } catch (error) {
    console.error("Error al consultar el detalle de compra:", error)
  }
}

const descargarFacturaPDF = async (ventaId) => {
  descargandoPdf.value = true
  try {
    // costos=1 → copia de uso interno, con el precio de compra de cada producto, el costo y la ganancia.
    // La nota que se le da al cliente (la del POS) se pide sin esto y no lleva costos.
    const response = await api.get(`/ventas/${ventaId}/pdf`, { params: { costos: 1 }, responseType: 'blob' })
    const url = window.URL.createObjectURL(new Blob([response.data], { type: 'application/pdf' }))
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', `Venta_${ventaId}_con_costos.pdf`)
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.URL.revokeObjectURL(url)
  } catch (error) {
    console.error("No se pudo generar o descargar el documento PDF", error)
    alert('❌ No se pudo descargar el PDF: ' + (error.response?.data?.detail || error.message))
  } finally {
    descargandoPdf.value = false
  }
}

const exportarExcel = async () => {
  exportando.value = true
  try {
    const blob = await reportesService.descargarExcel(fechaDesde.value, fechaHasta.value)
    const url = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', `Reporte_${fechaDesde.value}_a_${fechaHasta.value}.xlsx`)
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.URL.revokeObjectURL(url)
  } catch (error) {
    console.error("No se pudo generar el Excel", error)
    alert('❌ No se pudo generar el Excel: ' + (error.response?.data?.detail || error.message))
  } finally {
    exportando.value = false
  }
}

onMounted(() => {
  cargarDatosReportes()
})

const maxUnidades = computed(() => {
  if (topProductos.value.length === 0) return 1
  return Math.max(...topProductos.value.map(p => p.unidades))
})
</script>