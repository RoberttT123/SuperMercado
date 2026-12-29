<template>
  <div class="p-8 pl-10 max-w-full">
    <div class="mb-6 flex justify-between items-end border-b border-brand-soft pb-4">
      <div>
        <h1 class="text-3xl font-black text-brand mb-1">🛒 Punto de Venta</h1>
        <p class="text-gray-500 text-sm">Caja #1 · Cajero: {{ cajeroActual }}</p>
      </div>
      <div v-if="!cajaStore.cajaAbierta" class="bg-red-100 text-red-700 px-4 py-2 rounded-lg font-bold border border-red-200">
        🔒 No hay caja abierta. Ve a Control de Caja.
      </div>
    </div>

    <div v-if="faltaInstalarCompras" data-testid="aviso-falta-sql-compras"
      class="mb-6 bg-amber-50 border border-amber-300 text-amber-900 rounded-xl p-4 text-sm">
      <div class="font-black">⚠️ Falta un paso para ver las compras por fecha en el POS</div>
      <p class="mt-1">
        En Supabase abre el <b>SQL Editor</b> y ejecuta el archivo <b>backend-pdf/sql/lotes_compra.sql</b> (debe aparecer «Listo»).
        Después recarga esta página. Mientras tanto el POS vende como siempre, pero no puede mostrar ni elegir de qué compra sale cada producto.
      </p>
    </div>

    <div class="grid grid-cols-1 lg:grid-cols-5 gap-6" v-if="cajaStore.cajaAbierta">

      <div class="lg:col-span-3 flex flex-col gap-6">

        <!-- Promos de hoy (solo en los negocios que tienen promociones) -->
        <div v-if="usaPromos && promosVigentes.length > 0"
          class="bg-white rounded-2xl p-4 shadow-sm border border-brand-soft" data-testid="promos-de-hoy">
          <div class="flex items-center justify-between mb-2">
            <h2 class="text-sm font-black text-brand uppercase tracking-wider">🎁 Promos de hoy</h2>
            <button @click="cargarVigentes" class="text-xs text-gray-400 hover:text-brand font-bold" title="Actualizar">🔄 Actualizar</button>
          </div>
          <div class="flex gap-3 overflow-x-auto pb-1">
            <div v-for="pr in promosVigentes" :key="pr.id"
              class="shrink-0 w-64 bg-brand-tint border border-brand-line rounded-xl p-3 flex flex-col gap-2">
              <div class="font-bold text-sm text-ink leading-tight">{{ pr.nombre }}</div>
              <div class="text-xs text-gray-600 leading-snug flex-1">{{ pr.regla }}</div>
              <button @click="agregarPromo(pr)"
                class="bg-brand hover:bg-brand-dark text-white font-bold text-xs py-1.5 px-3 rounded-lg transition-colors">
                ➕ Agregar al carrito
              </button>
            </div>
          </div>
        </div>

        <div class="bg-white rounded-2xl p-6 shadow-sm border border-brand-soft">
          <h2 class="text-lg font-bold text-brand mb-4">📊 Escanear o Buscar Producto</h2>

          <div class="flex gap-4 mb-4">
            <label class="flex items-center gap-2 cursor-pointer">
              <input type="radio" v-model="metodoBusqueda" value="codigo" class="text-brand" />
              <span class="text-sm font-medium">Código de barras</span>
            </label>
            <label class="flex items-center gap-2 cursor-pointer">
              <input type="radio" v-model="metodoBusqueda" value="nombre" class="text-brand" />
              <span class="text-sm font-medium">Búsqueda por nombre</span>
            </label>
          </div>

          <div v-if="metodoBusqueda === 'codigo'" class="flex gap-3">
            <input type="text" v-model="codigoInput" @keyup.enter="escanearCodigo" @keydown.esc="limpiarBusqueda" ref="inputCodigo"
              placeholder="Escanea o escribe el código..."
              class="flex-1 px-4 py-2 rounded-lg border border-gray-200 focus:outline-none focus:border-brand" autofocus />
            <input type="number" v-model.number="cantidadScan" min="1"
              class="w-24 px-4 py-2 rounded-lg border border-gray-200 focus:outline-none focus:border-brand" />
          </div>

          <div v-if="metodoBusqueda === 'nombre'">
            <input type="text" v-model="nombreBusq" @keydown.esc="limpiarBusqueda" ref="inputNombre" placeholder="Escribe el nombre... aparece solo"
              class="w-full px-4 py-2 rounded-lg border border-gray-200 focus:outline-none focus:border-brand" autofocus />
          </div>

          <div v-if="errorBusqueda" class="mt-2 p-3 bg-red-50 text-red-600 rounded-lg text-sm border border-red-200">
            {{ errorBusqueda }}
          </div>

          <div v-if="buscando" class="mt-2 text-center text-sm text-gray-500">🔍 Buscando...</div>

          <!-- La lista se queda a la vista al agregar un producto, para seguir agregando los demás de la misma búsqueda -->
          <div v-if="resultadosBusqueda.length > 0" class="mt-3" data-testid="resultados-busqueda">
            <div class="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 mb-1.5 text-xs text-gray-500">
              <span data-testid="resumen-resultados">
                {{ resultadosBusqueda.length }} {{ resultadosBusqueda.length === 1 ? 'producto encontrado' : 'productos encontrados' }}
                <span v-if="resultadosBusqueda.length >= 10"> · se muestran hasta 10: escribe un poco más para afinar</span>
              </span>
              <button type="button" @click="limpiarBusqueda" data-testid="limpiar-busqueda" title="Borra lo escrito y esta lista (tecla Esc)"
                class="shrink-0 font-bold text-gray-500 hover:text-red-600 transition-colors">
                ✖ Limpiar búsqueda
              </button>
            </div>
          <div data-testid="lista-resultados"
            class="border border-gray-200 rounded-xl overflow-y-auto overflow-x-hidden max-h-[60vh] shadow-sm transition-opacity"
            :class="resultadosViejos ? 'opacity-50 pointer-events-none' : ''">
            <div v-for="prod in resultadosBusqueda" :key="prod.id"
              class="p-3 border-b border-gray-100 last:border-0 hover:bg-brand-tint/50 transition-colors">

              <div class="mb-2">
                <span class="font-bold text-sm">{{ prod.nombre }}</span>
                <span class="text-xs text-gray-400 ml-2">{{ prod.codigo }}</span>
              </div>

              <div v-if="!prod.niveles || prod.niveles.length === 0" class="text-xs text-gray-400 italic">
                ⚠️ Este producto no tiene niveles de venta configurados en Inventario.
              </div>

              <div v-else class="space-y-2">
                <div v-for="nivel in prod.niveles" :key="nivel.id" class="rounded-lg p-2"
                  :class="llevoDelNivel(nivel) > 0 ? 'bg-brand-tint ring-1 ring-brand-line' : 'bg-gray-50'">
                  <div class="flex flex-wrap items-center justify-between gap-2">
                    <div class="flex items-center gap-2">
                      <span class="text-lg">{{ nivelIcono(nivel.nivel) }}</span>
                      <div class="leading-tight">
                        <div class="font-bold text-sm capitalize">{{ nivel.nivel }} · Bs. {{ nivel.precio_venta.toFixed(2) }}</div>
                        <div class="text-xs" :class="nivel.stock > nivel.stock_minimo ? 'text-green-600' : nivel.stock > 0 ? 'text-yellow-600' : 'text-red-500'">
                          Stock: {{ nivel.stock }}
                        </div>
                        <div v-if="llevoDelNivel(nivel) > 0" data-testid="en-carrito" class="text-xs font-bold text-brand-dark">
                          🛒 En el carrito: {{ llevoDelNivel(nivel) }}
                        </div>
                      </div>
                    </div>
                    <div class="flex items-center gap-2">
                      <input type="number" min="1" v-model.number="cantidadChip[nivel.id]"
                        class="w-14 px-1 py-1.5 border rounded-lg text-center text-sm focus:outline-none focus:border-brand">
                      <button @click="agregarPreguntando(prod, nivel, cantidadChip[nivel.id] || 1)"
                        :disabled="nivel.stock <= 0"
                        class="bg-brand hover:bg-brand-dark disabled:opacity-40 disabled:cursor-not-allowed text-white font-bold text-xs py-1.5 px-3 rounded-lg transition-colors">
                        ➕ Agregar
                      </button>
                    </div>
                  </div>
                  <div v-if="tieneComprasDistintas(nivel)" data-testid="aviso-precios-distintos" class="mt-1 text-[11px] font-bold text-amber-700">
                    📅 Compras a distinto precio ({{ rangoComprasTexto(nivel) }}): te pregunta de cuál vender
                  </div>
                </div>

                <!-- Compras de este producto: fecha, precio de compra y cuántas quedan de cada una -->
                <div v-for="nivel in prod.niveles.filter(n => n.lotes && n.lotes.length)" :key="'lotes-' + nivel.id"
                  data-testid="compras-del-producto" class="rounded-lg border border-amber-200 bg-amber-50/60 p-2">
                  <div class="mb-1">
                    <div class="text-[11px] font-bold text-amber-900">📅 Compras de <span class="capitalize">{{ nivel.nivel }}</span> · a qué precio se compró cada una</div>
                    <div v-if="tieneComprasDistintas(nivel)" class="text-[10px] text-amber-800">«➕ Agregar» (arriba) te pregunta de cuál compra vender. «De esta compra» la agrega directo.</div>
                    <div v-else class="text-[10px] text-amber-800">«➕ Agregar» (arriba) vende primero lo más antiguo. «De esta compra» vende de esa compra en concreto.</div>
                  </div>
                  <div v-for="capa in nivel.lotes" :key="capa.lote_id" :data-lote="capa.lote_id"
                    class="flex flex-wrap items-center justify-between gap-2 py-1 border-t border-amber-100 first:border-0">
                    <div class="text-xs leading-tight">
                      <span class="font-bold text-gray-800">{{ capa.es_base ? 'Stock anterior' : formatoDia(capa.fecha) }}</span>
                      <span class="text-gray-500"> · compra </span><span class="font-bold text-brand-dark">Bs. {{ capa.precio_compra.toFixed(2) }}</span>
                      <span class="text-gray-500"> · quedan {{ capa.disponible }}</span>
                      <span v-if="llevoDeCompra(nivel, capa) > 0" class="font-bold text-brand-dark"> · en el carrito {{ llevoDeCompra(nivel, capa) }}</span>
                    </div>
                    <div class="flex items-center gap-1 shrink-0">
                      <input type="number" min="1" :max="capa.disponible" v-model.number="cantidadLote[claveLote(nivel, capa)]"
                        class="w-12 px-1 py-1 border rounded-lg text-center text-xs focus:outline-none focus:border-brand">
                      <button @click="agregarAlCarrito(prod, nivel, cantidadLote[claveLote(nivel, capa)] || 1, capa)"
                        class="bg-white border border-brand text-brand hover:bg-brand hover:text-white font-bold text-xs py-1 px-2 rounded-lg transition-colors">
                        ➕ De esta compra
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
          </div>
        </div>

        <div class="bg-white rounded-2xl p-6 shadow-sm border border-brand-soft flex-1">
          <h2 class="text-lg font-bold text-brand mb-4">🛒 Carrito ({{ carrito.length }} items)</h2>

          <div v-if="carrito.length === 0"
            class="bg-brand-tint text-brand-dark p-4 rounded-lg text-center border border-brand-soft">
            El carrito está vacío. Escanea o busca un producto para comenzar.
          </div>

          <div v-else class="overflow-x-auto">
            <table class="w-full text-left border-collapse">
              <thead>
                <tr class="border-b-2 border-brand-soft text-sm text-gray-500">
                  <th class="pb-2">Producto</th>
                  <th class="pb-2 w-24">Cant.</th>
                  <th class="pb-2">Precio</th>
                  <th class="pb-2">Subtotal</th>
                  <th class="pb-2 text-center">—</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-gray-100">
                <tr v-for="(item, index) in carrito" :key="index" class="hover:bg-gray-50">
                  <td class="py-3 font-medium">
                    {{ item.nombre }}
                    <span class="block text-xs text-blue-600 font-normal capitalize">
                      {{ nivelIcono(item.nivelNombre) }} {{ item.nivelNombre }}
                    </span>
                    <span v-if="item.conCompras" data-testid="origen-compra" class="block text-[11px] text-amber-700 font-normal normal-case">
                      📅 {{ textoOrigen(item) }}
                    </span>
                  </td>
                  <td class="py-3">
                    <input type="number" v-model.number="item.cantidad"
                      @input="recalcularSubtotal(item)" min="1"
                      class="w-16 p-1 border rounded text-center focus:outline-none focus:border-brand" />
                  </td>
                  <td class="py-3">
                    <input v-if="puedePrecioManual" type="number" v-model.number="item.precio_unitario"
                      @input="recalcularSubtotal(item)" min="0" step="0.01"
                      class="w-20 p-1 border rounded text-center focus:outline-none focus:border-brand" />
                    <span v-else class="font-medium">Bs. {{ Number(item.precio_unitario).toFixed(2) }}</span>
                    <div v-if="puedePrecioManual && item.precio_unitario < item.precio_compra" class="text-[10px] text-red-500 font-bold mt-0.5">
                      ⚠️ bajo costo (Bs. {{ item.precio_compra.toFixed(2) }})
                    </div>
                    <div v-if="usaPromos && esPrecioManual(item)" class="text-[10px] text-amber-600 font-bold mt-0.5">
                      ✋ precio cambiado: sin promociones
                    </div>
                  </td>
                  <td class="py-3 font-bold text-ink">Bs. {{ item.subtotal.toFixed(2) }}</td>
                  <td class="py-3 text-center">
                    <button @click="eliminarDelCarrito(index)"
                      class="text-red-500 hover:text-red-700 bg-red-50 p-2 rounded hover:bg-red-100 transition-colors">
                      🗑️
                    </button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          <!-- Promociones que el servidor aplicó a este carrito -->
          <div v-if="usaPromos && carrito.length > 0" class="mt-4 flex flex-col gap-3" data-testid="panel-promos">
            <div v-if="calculando" class="text-xs text-gray-500">⏳ Calculando promociones...</div>

            <div v-if="errorCalculo" class="bg-red-50 border border-red-200 text-red-700 rounded-xl p-3 text-sm font-medium flex flex-wrap items-center gap-2">
              <span class="flex-1">⚠️ {{ errorCalculo }}</span>
              <button @click="programarCalculo({ inmediato: true })"
                class="bg-white border border-red-300 text-red-700 font-bold text-xs py-1 px-3 rounded-lg hover:bg-red-100">
                🔄 Reintentar
              </button>
            </div>

            <div v-if="calculo && calculo.promos.length > 0" class="bg-amber-50 border border-amber-200 rounded-xl p-4">
              <h3 class="font-black text-amber-800 mb-2">🎁 Promociones aplicadas</h3>
              <div v-for="pr in calculo.promos" :key="pr.id"
                class="flex items-start justify-between gap-3 py-2 border-b border-amber-100 last:border-0">
                <div class="min-w-0">
                  <div class="font-bold text-sm text-ink">
                    {{ pr.nombre }}
                    <span v-if="pr.veces > 1" class="text-xs text-gray-500 font-normal">× {{ pr.veces }} veces</span>
                  </div>
                  <div v-for="r in pr.regalos" :key="r.nivel_id" class="text-xs text-amber-700 font-bold">
                    🎁 Regalo: {{ r.cantidad }} × {{ r.nombre }} <span class="font-normal">(Bs. 0.00)</span>
                  </div>
                  <div v-if="pr.descuento > 0" class="text-xs text-gray-500">Descuento de Bs. {{ pr.descuento.toFixed(2) }}</div>
                </div>
                <div class="text-right shrink-0">
                  <div class="font-black text-green-700 text-sm">Ahorra Bs. {{ pr.ahorro.toFixed(2) }}</div>
                  <button @click="quitarPromo(pr)" class="text-xs text-red-500 font-bold hover:underline">✕ Quitar</button>
                </div>
              </div>
              <div class="flex justify-between items-center mt-2 text-sm">
                <span class="font-bold text-amber-900">Ahorro del cliente</span>
                <span class="font-black text-green-700">Bs. {{ calculo.ahorro_total.toFixed(2) }}</span>
              </div>
            </div>

            <div v-for="(a, i) in (calculo ? calculo.avisos : [])" :key="'aviso' + i"
              class="bg-yellow-50 border border-yellow-200 text-yellow-800 rounded-lg px-3 py-2 text-xs font-bold">
              ⚠️ {{ a }}
            </div>

            <div v-if="promosQuitadas.length > 0" class="flex flex-wrap items-center gap-2 text-xs">
              <span class="text-gray-500">Promociones que quitaste:</span>
              <button v-for="p in promosQuitadas" :key="p.id" @click="devolverPromo(p)"
                class="bg-white border border-gray-300 text-gray-700 font-bold rounded-full px-3 py-1 hover:bg-brand-tint">
                ↩ {{ p.nombre }}
              </button>
            </div>
          </div>
        </div>
      </div>

      <div class="lg:col-span-2 flex flex-col gap-6">

        <!-- Cliente y crédito -->
        <div class="bg-white rounded-2xl p-6 shadow-sm border border-brand-soft flex flex-col gap-3">
          <label class="block text-sm font-bold text-gray-700">👤 Cliente (opcional)</label>

          <div v-if="!clienteSeleccionado">
            <input v-model="busquedaCliente" type="text" placeholder="Buscar cliente por nombre..."
              class="w-full px-4 py-2 rounded-lg border border-gray-200 focus:outline-none focus:border-brand text-sm">
            <div v-if="resultadosClientes.length > 0" class="mt-2 border border-gray-200 rounded-xl overflow-hidden">
              <div v-for="c in resultadosClientes" :key="c.id" @click="seleccionarCliente(c)"
                class="p-2 hover:bg-brand-tint cursor-pointer border-b border-gray-100 last:border-0 text-sm transition-colors">
                <div class="font-bold">{{ c.nombre }}</div>
                <div class="text-xs text-gray-400">Debe: Bs. {{ c.saldo_pendiente.toFixed(2) }} · Límite: Bs. {{ c.limite_credito.toFixed(2) }}</div>
              </div>
            </div>
          </div>
          <div v-else class="flex items-center justify-between bg-brand-tint border border-brand-line rounded-lg p-3">
            <div>
              <div class="font-bold text-sm">{{ clienteSeleccionado.nombre }}</div>
              <div class="text-xs text-gray-500">Debe: Bs. {{ clienteSeleccionado.saldo_pendiente.toFixed(2) }} · Límite: Bs. {{ clienteSeleccionado.limite_credito.toFixed(2) }}</div>
            </div>
            <button @click="quitarCliente" class="text-red-500 text-xs font-bold hover:underline">✕ Quitar</button>
          </div>

          <label class="flex items-center gap-2 mt-1" :class="{ 'opacity-40 cursor-not-allowed': !puedeVenderCredito }">
            <input type="checkbox" v-model="esCredito" :disabled="!puedeVenderCredito">
            <span class="text-sm font-bold text-gray-700">🧾 Vender a crédito (fiado)</span>
          </label>
          <p v-if="clienteSeleccionado && clienteSeleccionado.limite_credito <= 0" class="text-xs text-red-500 -mt-1">
            ⚠️ Este cliente no tiene línea de crédito habilitada (límite Bs. 0). Edítalo en Clientes si quieres darle crédito.
          </p>

          <div v-if="esCredito" class="bg-gray-50 p-3 rounded-lg border border-gray-200">
            <label class="block text-xs font-bold text-gray-600 mb-1">💵 Monto que paga ahora (Bs.)</label>
            <input type="number" v-model.number="montoRecibido" min="0" step="0.5"
              class="w-full px-3 py-2 rounded-lg border border-gray-200 focus:outline-none focus:border-brand text-sm">
            <p class="text-xs mt-2 text-gray-600">
              Queda a crédito: <strong class="text-red-600">Bs. {{ saldoACredito.toFixed(2) }}</strong>
            </p>
            <div v-if="advertenciaCredito" class="mt-2 bg-red-50 text-red-700 text-xs font-bold p-2 rounded-lg border border-red-200">
              ⚠️ {{ advertenciaCredito }}
            </div>
          </div>
        </div>

        <div class="bg-white rounded-2xl p-6 shadow-sm border border-brand-soft flex flex-col gap-4">

          <div v-if="puedeDescuentoManual">
            <label class="block text-sm font-bold text-gray-700 mb-1">🏷️ Descuento (Bs.)</label>
            <input type="number" v-model.number="descuento" min="0" :max="subtotal" step="0.5"
              class="w-full px-4 py-2 rounded-lg border border-gray-200 focus:outline-none focus:border-brand" />
          </div>

          <!-- Cómo se llegó al total (solo cuando hay promociones aplicadas) -->
          <div v-if="usaPromos && calculo && (calculo.descuento_promos > 0 || calculo.valor_regalos > 0)"
            class="text-sm bg-gray-50 border border-gray-200 rounded-lg p-3 flex flex-col gap-1" data-testid="desglose">
            <div class="flex justify-between">
              <span class="text-gray-600">Subtotal</span>
              <span class="font-bold">Bs. {{ (calculo.subtotal + calculo.descuento_promos).toFixed(2) }}</span>
            </div>
            <div v-if="calculo.descuento_promos > 0" class="flex justify-between text-green-700">
              <span>🎁 Promociones</span>
              <span class="font-bold">− Bs. {{ calculo.descuento_promos.toFixed(2) }}</span>
            </div>
            <div v-if="calculo.valor_regalos > 0" class="flex justify-between text-amber-700">
              <span>🎁 Regalos incluidos</span>
              <span class="font-bold">Bs. {{ calculo.valor_regalos.toFixed(2) }} gratis</span>
            </div>
            <div v-if="descuento > 0" class="flex justify-between text-green-700">
              <span>🏷️ Descuento</span>
              <span class="font-bold">− Bs. {{ descuento.toFixed(2) }}</span>
            </div>
            <div v-if="regalosDelCarrito.length > 0" class="mt-1 bg-amber-50 border border-amber-200 rounded-lg px-3 py-2" data-testid="regalos-a-entregar">
              <div class="text-xs font-black text-amber-800 uppercase tracking-wide mb-1">🎁 Entregar gratis</div>
              <div v-for="r in regalosDelCarrito" :key="r.nivel_id" class="font-bold text-amber-900">{{ r.cantidad }} × {{ r.nombre }}</div>
            </div>
          </div>

          <div class="bg-brand-bg border-2 border-brand rounded-xl p-4 text-center mt-2">
            <div class="text-sm font-black text-brand-dark uppercase tracking-widest mb-1">Total a Pagar</div>
            <div class="text-4xl font-black text-ink">Bs. {{ total.toFixed(2) }}</div>
          </div>

          <hr class="border-gray-200" />

          <div>
            <label class="block text-sm font-bold text-gray-700 mb-2">💳 Método de pago:</label>
            <div class="grid grid-cols-3 gap-2">
              <button @click="metodoPago = 'efectivo'"
                :class="['py-2 px-1 text-sm font-bold rounded-lg border transition-colors',
                  metodoPago === 'efectivo' ? 'bg-brand text-white border-brand' : 'bg-white text-gray-600 border-gray-200 hover:bg-gray-50']">
                💵 Efectivo
              </button>
              <button @click="metodoPago = 'qr'"
                :class="['py-2 px-1 text-sm font-bold rounded-lg border transition-colors',
                  metodoPago === 'qr' ? 'bg-brand text-white border-brand' : 'bg-white text-gray-600 border-gray-200 hover:bg-gray-50']">
                📱 QR
              </button>
              <button @click="metodoPago = 'tarjeta'"
                :class="['py-2 px-1 text-sm font-bold rounded-lg border transition-colors',
                  metodoPago === 'tarjeta' ? 'bg-brand text-white border-brand' : 'bg-white text-gray-600 border-gray-200 hover:bg-gray-50']">
                💳 Tarjeta
              </button>
            </div>
          </div>

          <div v-if="metodoPago === 'efectivo' && !esCredito" class="bg-gray-50 p-4 rounded-xl border border-gray-200">
            <label class="block text-sm font-bold text-gray-700 mb-1">💵 Monto recibido (Bs.)</label>
            <input type="number" v-model.number="montoRecibido" min="0"
              class="w-full px-4 py-2 mb-3 rounded-lg border border-gray-300 focus:outline-none focus:border-brand" />
            <div class="flex justify-between items-center text-lg">
              <span class="font-bold text-gray-600">Cambio:</span>
              <span :class="['font-black text-2xl', cambio >= 0 ? 'text-green-600' : 'text-red-500']">
                Bs. {{ cambio.toFixed(2) }}
              </span>
            </div>
          </div>

          <div>
            <label class="block text-sm font-bold text-gray-700 mb-1">📝 Notas (opcional)</label>
            <input type="text" v-model="notasVenta" placeholder="Detalles de la venta..."
              class="w-full px-4 py-2 rounded-lg border border-gray-200 focus:outline-none focus:border-brand" />
          </div>

          <div class="grid grid-cols-2 gap-3 mt-4">
            <button @click="procesarVenta" :disabled="!puedeCobrar"
              :class="['py-3 rounded-xl font-black text-lg transition-all',
                puedeCobrar ? 'bg-[#4CAF50] hover:bg-[#43A047] text-white shadow-md' : 'bg-gray-200 text-gray-400 cursor-not-allowed']">
              {{ procesando ? '⏳...' : '✅ COBRAR' }}
            </button>
            <button @click="cancelarVenta"
              class="py-3 rounded-xl font-bold text-lg border-2 border-gray-200 text-gray-600 hover:bg-gray-50 transition-all">
              🗑️ Cancelar
            </button>
          </div>

          <div v-if="ventaOk" class="mt-4 p-4 bg-green-50 border border-green-200 rounded-xl text-center">
            <div class="text-green-600 text-3xl mb-2">✅</div>
            <h3 class="font-black text-green-800">¡Venta completada!</h3>
            <p class="text-sm text-green-700 mt-1">
              Nº {{ ventaOk.numero }} · Total: <strong>Bs. {{ ventaOk.total.toFixed(2) }}</strong>
            </p>
            <p v-if="ventaOk.cambio > 0" class="text-sm text-green-600 mt-1">
              Cambio: Bs. {{ ventaOk.cambio.toFixed(2) }}
            </p>
            <p v-if="ventaOk.ahorro > 0" class="text-sm text-amber-700 font-bold mt-1">
              🎁 Ahorro con promociones: Bs. {{ ventaOk.ahorro.toFixed(2) }}
            </p>
            <p class="text-xs text-gray-400 mt-2">📄 Nota de venta generada automáticamente</p>
            <button @click="ventaOk = null"
              class="mt-3 bg-white text-green-700 text-sm font-bold py-1 px-4 rounded border border-green-300 hover:bg-green-100">
              🔄 Nueva venta
            </button>
          </div>
        </div>

        <div class="bg-white rounded-2xl p-4 shadow-sm border border-brand-soft flex justify-between items-center">
          <div>
            <p class="text-xs font-bold text-gray-400 uppercase">Ventas Hoy</p>
            <p class="text-xl font-black text-ink">{{ ventasHoyCount }}</p>
          </div>
          <div class="text-right">
            <p class="text-xs font-bold text-gray-400 uppercase">Total Hoy</p>
            <p class="text-xl font-black text-brand">Bs. {{ totalHoyMonto.toFixed(2) }}</p>
          </div>
        </div>

      </div>
    </div>

    <div v-else class="text-center py-16 text-gray-400">
      <div class="text-5xl mb-4">🔒</div>
      <div class="font-bold text-lg">No hay caja abierta</div>
      <p class="text-sm mt-2">Ve a <router-link to="/caja" class="text-brand font-bold hover:underline">Control de Caja</router-link> para abrir la caja.</p>
    </div>

    <!-- Ventana: ¿de cuál compra vendes? (solo si el producto tiene compras a distinto precio de compra) -->
    <div v-if="eleccion" data-testid="modal-elegir-compra" role="dialog" aria-modal="true" aria-labelledby="titulo-elegir-compra"
      class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50" @click.self="cerrarEleccion">
      <form class="bg-white rounded-2xl shadow-2xl w-full max-w-lg max-h-[92vh] flex flex-col" novalidate
        @submit.prevent="confirmarEleccion" @keydown.esc="cerrarEleccion">
        <div class="p-5 border-b border-gray-100">
          <h3 id="titulo-elegir-compra" class="text-xl font-black text-brand">¿De cuál compra vendes?</h3>
          <p class="text-sm text-gray-600 mt-1">
            <span class="font-bold text-gray-800">{{ eleccion.producto.nombre }}</span>
            · <span class="capitalize">{{ eleccion.nivel.nivel }}</span>
            · se vende a Bs. {{ Number(eleccion.nivel.precio_venta).toFixed(2) }}
          </p>
          <p class="text-xs text-gray-500 mt-1">
            Tiene compras a distinto precio. Elige de cuál sale lo que vendes: así los reportes muestran la ganancia correcta.
          </p>
        </div>

        <div class="p-5 overflow-y-auto space-y-2">
          <label data-testid="opcion-compra" data-opcion="auto"
            class="flex items-start gap-3 p-3 rounded-xl border cursor-pointer transition-colors"
            :class="eleccion.clave === 'auto' ? 'border-brand bg-brand-tint' : 'border-gray-200 hover:bg-gray-50'">
            <input type="radio" name="compra-elegida" value="auto" v-model="eleccion.clave" class="mt-1" />
            <div class="text-sm leading-tight">
              <div class="font-bold text-gray-800">Lo más antiguo primero <span class="text-xs font-normal text-gray-500">(automático)</span></div>
              <div class="text-xs text-gray-600 mt-0.5" data-testid="reparto-automatico">{{ textoRepartoAutomatico }}</div>
            </div>
          </label>

          <label v-for="capa in comprasDisponibles(eleccion.nivel)" :key="capa.lote_id"
            data-testid="opcion-compra" :data-opcion="capa.lote_id"
            class="flex items-start gap-3 p-3 rounded-xl border cursor-pointer transition-colors"
            :class="eleccion.clave === capa.lote_id ? 'border-brand bg-brand-tint' : 'border-gray-200 hover:bg-gray-50'">
            <input type="radio" name="compra-elegida" :value="capa.lote_id" v-model="eleccion.clave" class="mt-1" />
            <div class="text-sm leading-tight">
              <div>
                <span class="font-bold text-gray-800">{{ capa.es_base ? 'Stock anterior' : formatoDia(capa.fecha) }}</span>
                <span class="text-gray-500"> · compra </span><span class="font-bold text-brand-dark">Bs. {{ Number(capa.precio_compra).toFixed(2) }}</span>
              </div>
              <div class="text-xs text-gray-500 mt-0.5">
                quedan {{ capa.disponible }}<span v-if="llevoDeCompra(eleccion.nivel, capa) > 0"> · ya llevas {{ llevoDeCompra(eleccion.nivel, capa) }} en el carrito</span>
              </div>
            </div>
          </label>
        </div>

        <div class="px-5 pb-3 flex items-center gap-3">
          <label for="cantidad-eleccion" class="text-sm font-bold text-gray-700">Cantidad</label>
          <input id="cantidad-eleccion" ref="inputCantidadEleccion" type="number" min="1" :max="maximoEleccion" v-model.number="eleccion.cantidad"
            data-testid="cantidad-eleccion"
            class="w-24 px-2 py-1.5 border rounded-lg text-center focus:outline-none focus:border-brand" />
          <span class="text-xs text-gray-500">Se pueden agregar hasta {{ maximoEleccion }}</span>
        </div>
        <div v-if="eleccion.error" data-testid="error-eleccion" class="mx-5 mb-3 text-sm bg-red-50 border border-red-200 text-red-700 rounded-lg p-2">{{ eleccion.error }}</div>

        <div class="p-5 border-t border-gray-100 flex gap-3">
          <button type="submit" data-testid="confirmar-eleccion"
            class="flex-1 bg-brand hover:bg-brand-dark text-white font-bold py-3 rounded-lg">➕ Agregar al carrito</button>
          <button type="button" @click="cerrarEleccion" data-testid="cancelar-eleccion"
            class="flex-1 bg-gray-100 hover:bg-gray-200 text-gray-700 font-bold py-3 rounded-lg">Cancelar</button>
        </div>
      </form>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { useAuthStore } from '@/stores/authStore'
import { useCajaStore } from '@/stores/cajaStore'
import { useNegocioStore } from '@/stores/negocioStore'
import posService from '@/services/posService'
import clientesService from '@/services/clientesService'
import promocionesService from '@/services/promocionesService'
import { formatoDia } from '@/lib/fechas'

const authStore = useAuthStore()
const cajaStore = useCajaStore()
const negocioStore = useNegocioStore()

const cajeroActual = ref(authStore.user?.username || 'Cajero')
const ventasHoyCount = ref(0)
const totalHoyMonto = ref(0)

const metodoBusqueda = ref('codigo')
const codigoInput = ref('')
const cantidadScan = ref(1)
const nombreBusq = ref('')
const resultadosBusqueda = ref([])
const terminoMostrado = ref('')   // lo que se buscó para la lista que se ve ahora
const buscando = ref(false)
const errorBusqueda = ref('')
const cantidadChip = ref({})
const cantidadLote = ref({})     // cuántas unidades agregar de cada compra (clave: nivel + compra)
const inputCodigo = ref(null)
const inputNombre = ref(null)
const inputCantidadEleccion = ref(null)
// Ventana «¿de cuál compra vendes?»: { producto, nivel, cantidad, clave: 'auto' | id de la compra, error }
const eleccion = ref(null)

// Mientras se escribe otra cosa y llegan los resultados nuevos, la lista de antes se ve apagada y no se puede tocar
// (así no se agrega por error un producto de la búsqueda anterior).
const resultadosViejos = computed(() => {
  const escrito = nombreBusq.value.trim()
  return metodoBusqueda.value === 'nombre' && resultadosBusqueda.value.length > 0
    && escrito.length >= 2 && escrito !== terminoMostrado.value
})

const carrito = ref([])
const descuento = ref(0)
const metodoPago = ref('efectivo')
const montoRecibido = ref(0)
const notasVenta = ref('')
const ventaOk = ref(null)
const procesando = ref(false)

// ── Cliente y crédito ─────────────────────────────────────────────
const busquedaCliente = ref('')
const resultadosClientes = ref([])
const clienteSeleccionado = ref(null)
const esCredito = ref(false)

const puedeVenderCredito = computed(() =>
  !!clienteSeleccionado.value && clienteSeleccionado.value.limite_credito > 0
)

const nivelIcono = (nivel) => ({
  jaba: '🧃', caja: '📦', paquete: '🥡', bolsa: '🛍️', unidad: '🔹'
}[nivel] || '📦')

// ── Promociones y permisos del negocio ────────────────────────────
// Solo los negocios que las tienen prendidas (BoloMarket) calculan promociones. El servidor
// es quien decide qué promociones valen y cuánto cuesta todo; aquí solo se muestra y, al cobrar,
// se le dice qué total se estaba viendo para que no cobre a ciegas si algo cambió.
const usaPromos = computed(() => negocioStore.funcion('promociones'))
// En BoloMarket el cajero no puede cambiar precios ni dar descuentos libres (solo el administrador)
const puedePrecioManual = computed(() => negocioStore.permiso('precio_manual'))
const puedeDescuentoManual = computed(() => negocioStore.permiso('descuento_manual'))

const calculo = ref(null)          // última respuesta de /promociones/calcular
const calculando = ref(false)
const errorCalculo = ref('')
const promosQuitadas = ref([])     // [{ id, nombre }] que el cajero decidió no aplicar en esta venta
const promosVigentes = ref([])     // las de hoy, para la franja de arriba

const aCentavos = (n) => Math.round((Number(n) || 0) * 100)
// Un precio cambiado a mano queda fuera de las promociones (el servidor lo respeta igual)
const esPrecioManual = (item) => aCentavos(item.precio_unitario) !== aCentavos(item.precio_lista ?? item.precio_unitario)

const lineasParaServidor = computed(() =>
  carrito.value.map((item) => {
    const linea = {
      nivel_id: item.nivel_id,
      cantidad: Math.max(1, Math.trunc(Number(item.cantidad)) || 1),
    }
    if (esPrecioManual(item)) {
      linea.precio_unitario = Math.max(0, Number(item.precio_unitario) || 0)
      linea.precio_manual = true
    }
    return linea
  })
)
const claveCalculo = computed(() =>
  usaPromos.value ? JSON.stringify([lineasParaServidor.value, promosQuitadas.value.map((p) => p.id)]) : ''
)

let temporizadorCalculo = null
let secuenciaCalculo = 0

// Pide el total con promociones. Cada cambio del carrito cancela el pedido anterior (la respuesta
// que llega tarde se descarta) y, mientras se espera, no se puede cobrar.
const programarCalculo = ({ inmediato = false } = {}) => {
  clearTimeout(temporizadorCalculo)
  const mia = ++secuenciaCalculo
  if (!usaPromos.value || carrito.value.length === 0) {
    calculo.value = null
    calculando.value = false
    errorCalculo.value = ''
    return
  }
  calculando.value = true
  errorCalculo.value = ''
  temporizadorCalculo = setTimeout(async () => {
    try {
      const datos = await promocionesService.calcular(lineasParaServidor.value, promosQuitadas.value.map((p) => p.id))
      if (mia !== secuenciaCalculo) return
      calculo.value = datos
    } catch (e) {
      if (mia !== secuenciaCalculo) return
      calculo.value = null
      const detalle = e.response?.data?.detail
      errorCalculo.value = typeof detalle === 'string' && detalle
        ? detalle
        : 'No se pudo calcular el total con promociones. Revisa la conexión e inténtalo de nuevo.'
    } finally {
      if (mia === secuenciaCalculo) calculando.value = false
    }
  }, inmediato ? 0 : 350)
}
watch(claveCalculo, () => programarCalculo())

const quitarPromo = (pr) => {
  if (!promosQuitadas.value.some((p) => p.id === pr.id)) promosQuitadas.value.push({ id: pr.id, nombre: pr.nombre })
}
const devolverPromo = (pr) => {
  promosQuitadas.value = promosQuitadas.value.filter((p) => p.id !== pr.id)
}

const cargarVigentes = async () => {
  if (!usaPromos.value) {
    promosVigentes.value = []
    return
  }
  try {
    const datos = await promocionesService.vigentes()
    promosVigentes.value = datos.instalado === false ? [] : (datos.promociones || [])
  } catch (e) {
    promosVigentes.value = []
    console.error('Error cargando las promociones de hoy:', e)
  }
}
watch(usaPromos, () => cargarVigentes(), { immediate: true })

// Agrega al carrito todo lo que la promoción pide que lleve el cliente
const agregarPromo = (pr) => {
  const lleva = (pr.items || []).filter((i) => i.rol === 'lleva')
  const faltan = lleva.filter((i) => {
    const yaEnCarrito = carrito.value.find((c) => c.nivel_id === i.nivel_id)?.cantidad || 0
    return (i.stock || 0) < yaEnCarrito + i.cantidad
  })
  if (faltan.length > 0) {
    alert('⚠️ No hay stock suficiente para esta promoción:\n' +
      faltan.map((i) => `• ${i.nombre} (${i.nivel}): quedan ${i.stock}`).join('\n'))
    return
  }
  lleva.forEach((i) => agregarAlCarrito(
    { id: i.producto_id, codigo: i.codigo, nombre: i.nombre },
    { id: i.nivel_id, nivel: i.nivel, precio_venta: i.precio_venta, precio_compra: i.precio_compra, stock: i.stock },
    i.cantidad
  ))
}

// Lo que hay que entregar gratis (suma de los regalos de todas las promociones aplicadas)
const regalosDelCarrito = computed(() => {
  const porNivel = new Map()
  for (const pr of calculo.value?.promos || []) {
    for (const r of pr.regalos || []) {
      const previo = porNivel.get(r.nivel_id)
      porNivel.set(r.nivel_id, { nivel_id: r.nivel_id, nombre: r.nombre, cantidad: (previo?.cantidad || 0) + r.cantidad })
    }
  }
  return [...porNivel.values()]
})

const subtotalBruto = computed(() =>
  carrito.value.reduce((acc, item) => acc + item.subtotal, 0)
)
// Con promociones el subtotal es el que calculó el servidor (ya con los descuentos)
const subtotal = computed(() =>
  usaPromos.value && calculo.value ? calculo.value.subtotal : subtotalBruto.value
)
const total = computed(() =>
  Math.max(0, subtotal.value - (descuento.value || 0))
)
const cambio = computed(() => {
  if (metodoPago.value !== 'efectivo' || esCredito.value) return 0
  return (montoRecibido.value || 0) - total.value
})
const saldoACredito = computed(() => {
  if (!esCredito.value) return 0
  return Math.max(0, total.value - (montoRecibido.value || 0))
})
const advertenciaCredito = computed(() => {
  if (!esCredito.value || !clienteSeleccionado.value) return null
  const nuevoSaldo = clienteSeleccionado.value.saldo_pendiente + saldoACredito.value
  if (clienteSeleccionado.value.limite_credito > 0 && nuevoSaldo > clienteSeleccionado.value.limite_credito) {
    return `Este cliente quedaría debiendo Bs. ${nuevoSaldo.toFixed(2)}, superando su límite de Bs. ${clienteSeleccionado.value.limite_credito.toFixed(2)}.`
  }
  return null
})
const puedeCobrar = computed(() => {
  if (carrito.value.length === 0) return false
  if (procesando.value) return false
  // Con promociones no se cobra hasta tener el total que calculó el servidor
  if (usaPromos.value && (calculando.value || errorCalculo.value || !calculo.value)) return false
  if (esCredito.value) return puedeVenderCredito.value
  if (metodoPago.value === 'efectivo' && (montoRecibido.value || 0) < total.value) return false
  return true
})

watch(total, (newTotal) => {
  if (metodoPago.value === 'efectivo' && carrito.value.length > 0 && !esCredito.value) {
    montoRecibido.value = newTotal
  }
})

onMounted(async () => {
  await cajaStore.cargarEstado()
  await cargarResumenHoy()
})

const cargarResumenHoy = async () => {
  try {
    const resumen = await posService.getResumenHoy()
    ventasHoyCount.value = resumen.total_transacciones || 0
    totalHoyMonto.value = resumen.ingresos_totales || 0
  } catch (e) {
    console.error('Error cargando resumen:', e)
  }
}

let debounceClienteTimer = null
watch(busquedaCliente, (val) => {
  clearTimeout(debounceClienteTimer)
  if (!val || val.trim().length < 2) { resultadosClientes.value = []; return }
  debounceClienteTimer = setTimeout(async () => {
    try {
      resultadosClientes.value = await clientesService.buscarCliente(val.trim())
    } catch (e) { console.error(e) }
  }, 300)
})

const seleccionarCliente = (c) => {
  clienteSeleccionado.value = c
  busquedaCliente.value = ''
  resultadosClientes.value = []
  if (c.limite_credito <= 0) esCredito.value = false
}
const quitarCliente = () => {
  clienteSeleccionado.value = null
  esCredito.value = false
}

let debounceTimer = null

const ejecutarBusqueda = async (fn, term) => {
  buscando.value = true
  errorBusqueda.value = ''
  try {
    const resultados = await fn(term)
    resultadosBusqueda.value = resultados
    terminoMostrado.value = term
    resultados.forEach(prepararNiveles)
    if (resultados.length === 0) {
      errorBusqueda.value = `No se encontró ningún producto con "${term}"`
    }
  } catch (e) {
    resultadosBusqueda.value = []
    errorBusqueda.value = 'Error al buscar producto'
    console.error(e)
  } finally {
    buscando.value = false
  }
}

watch(nombreBusq, (val) => {
  clearTimeout(debounceTimer)
  if (!val || val.trim().length < 2) {
    resultadosBusqueda.value = []
    errorBusqueda.value = ''
    return
  }
  debounceTimer = setTimeout(() => {
    ejecutarBusqueda(posService.buscarPorNombre, val.trim())
  }, 300)
})

const escanearCodigo = async () => {
  const term = codigoInput.value.trim()
  if (!term) return

  buscando.value = true
  errorBusqueda.value = ''
  try {
    const resultados = await posService.buscarPorCodigo(term)
    if (resultados.length === 1 && resultados[0].niveles && resultados[0].niveles.length === 1) {
      agregarPreguntando(resultados[0], resultados[0].niveles[0], cantidadScan.value)
      codigoInput.value = ''
      cantidadScan.value = 1
      resultadosBusqueda.value = []
    } else if (resultados.length === 0) {
      errorBusqueda.value = `No se encontró ningún producto con código "${term}"`
    } else {
      resultadosBusqueda.value = resultados
      resultados.forEach(prepararNiveles)
    }
  } catch (e) {
    errorBusqueda.value = 'Error al buscar producto'
    console.error(e)
  } finally {
    buscando.value = false
  }
}

// Borra lo escrito, la lista y los avisos de la búsqueda (sin mover el cursor)
const reiniciarBusqueda = () => {
  clearTimeout(debounceTimer)
  nombreBusq.value = ''
  codigoInput.value = ''
  cantidadScan.value = 1
  resultadosBusqueda.value = []
  terminoMostrado.value = ''
  errorBusqueda.value = ''
}

// En el celular y la tablet no se manda el cursor al buscador: abriría el teclado de la pantalla encima de la lista
const esTactil = () => typeof window !== 'undefined' && !!window.matchMedia?.('(pointer: coarse)').matches

// El cursor vuelve al buscador con lo escrito seleccionado: escribir reemplaza la búsqueda anterior,
// el escáner sigue funcionando y un Enter suelto no vuelve a tocar el botón «➕ Agregar» que acaba de usarse.
const volverAlBuscador = () => {
  if (esTactil()) return
  nextTick(() => {
    const campo = metodoBusqueda.value === 'codigo' ? inputCodigo.value : inputNombre.value
    if (!campo) return
    campo.focus({ preventScroll: true })
    campo.select()
  })
}

// Botón «✖ Limpiar búsqueda» y tecla Esc
const limpiarBusqueda = () => {
  reiniciarBusqueda()
  volverAlBuscador()
}

// Cantidad inicial (1) de cada nivel y de cada compra que trae el resultado de la búsqueda
const claveLote = (nivel, capa) => `${nivel.id}:${capa.lote_id}`
const prepararNiveles = (producto) => (producto.niveles || []).forEach((n) => {
  if (!(n.id in cantidadChip.value)) cantidadChip.value[n.id] = 1
  ;(n.lotes || []).forEach((capa) => {
    const k = claveLote(n, capa)
    if (!(k in cantidadLote.value)) cantidadLote.value[k] = 1
  })
})

// Costo de las primeras `cantidad` unidades vendiendo lo más antiguo primero (promedio si abarca varias compras)
const costoMasAntiguoPrimero = (capas, cantidad, respaldo) => {
  let faltan = cantidad, gasto = 0
  for (const capa of capas) {
    const toma = Math.min(faltan, capa.disponible)
    gasto += toma * capa.precio_compra
    faltan -= toma
    if (faltan <= 0) break
  }
  if (faltan > 0) gasto += faltan * respaldo
  return cantidad > 0 ? gasto / cantidad : respaldo
}

// Texto de «de qué compra sale» en una línea del carrito
const textoOrigen = (item) => {
  if (item.lote_id === null) {
    return `Se vende lo más antiguo primero · costo Bs. ${Number(item.precio_compra).toFixed(2)}`
  }
  const cuando = item.lote_id === 0 ? 'Stock anterior' : `Compra del ${formatoDia(item.lote_fecha)}`
  return `${cuando} · costo Bs. ${Number(item.precio_compra).toFixed(2)}`
}

// ── Elegir de cuál compra se vende ────────────────────────────────
// Solo se pregunta cuando el producto tiene compras a precios de compra DISTINTOS (ej.: una a Bs. 5 y otra a Bs. 6).
const comprasDisponibles = (nivel) => (nivel.lotes || []).filter((c) => c.disponible > 0)
const preciosDeCompra = (nivel) => [...new Set(comprasDisponibles(nivel).map((c) => Number(c.precio_compra).toFixed(2)))]
const tieneComprasDistintas = (nivel) => preciosDeCompra(nivel).length > 1
const rangoComprasTexto = (nivel) => {
  const p = preciosDeCompra(nivel).map(Number).sort((a, b) => a - b)
  return p.length > 1 ? `Bs. ${p[0].toFixed(2)} a Bs. ${p[p.length - 1].toFixed(2)}` : ''
}

// Unidades del carrito que ya salen de esa compra en concreto (las líneas «automáticas» no cuentan: se reparten después)
const llevoDeCompra = (nivel, capa) =>
  carrito.value.filter((i) => i.nivel_id === nivel.id && i.lote_id === capa.lote_id).reduce((acc, i) => acc + i.cantidad, 0)
const llevoDelNivel = (nivel) =>
  carrito.value.filter((i) => i.nivel_id === nivel.id).reduce((acc, i) => acc + i.cantidad, 0)

// Cómo se repartirían `unidades` vendiendo lo más antiguo primero (las compras ya elegidas a mano se reservan antes)
const repartoAutomatico = (nivel, unidades) => {
  const partes = []
  let faltan = unidades
  for (const capa of comprasDisponibles(nivel)) {
    if (faltan <= 0) break
    const libres = Math.max(capa.disponible - llevoDeCompra(nivel, capa), 0)
    const toma = Math.min(faltan, libres)
    if (toma > 0) partes.push({ capa, toma })
    faltan -= toma
  }
  return partes
}

const textoRepartoAutomatico = computed(() => {
  const e = eleccion.value
  if (!e) return ''
  const cantidad = Number(e.cantidad)
  if (!Number.isFinite(cantidad) || cantidad <= 0) return ''
  const lineaAuto = carrito.value.find((i) => i.nivel_id === e.nivel.id && i.lote_id === null)
  const yaAuto = lineaAuto ? lineaAuto.cantidad : 0
  const antes = new Map(repartoAutomatico(e.nivel, yaAuto).map((p) => [p.capa.lote_id, p.toma]))
  const nuevas = repartoAutomatico(e.nivel, yaAuto + cantidad)
    .map((p) => ({ ...p, toma: p.toma - (antes.get(p.capa.lote_id) || 0) }))
    .filter((p) => p.toma > 0)
  if (nuevas.length === 0) return ''
  return 'Saldría: ' + nuevas.map((p) =>
    `${p.toma} × Bs. ${Number(p.capa.precio_compra).toFixed(2)} (${p.capa.es_base ? 'stock anterior' : formatoDia(p.capa.fecha)})`
  ).join(' + ')
})

const capaElegida = computed(() => {
  const e = eleccion.value
  return e && e.clave !== 'auto' ? comprasDisponibles(e.nivel).find((c) => c.lote_id === e.clave) || null : null
})

// Lo máximo que se puede agregar con la opción elegida (de esa compra, y sin pasar del stock del producto)
const maximoEleccion = computed(() => {
  const e = eleccion.value
  if (!e) return 0
  const delProducto = Math.max(e.nivel.stock - llevoDelNivel(e.nivel), 0)
  if (!capaElegida.value) return delProducto
  return Math.max(Math.min(capaElegida.value.disponible - llevoDeCompra(e.nivel, capaElegida.value), delProducto), 0)
})

// Botón «➕ Agregar» y escáner: si el producto tiene compras a distinto precio se pregunta de cuál vender;
// si no, se agrega directo como siempre.
const agregarPreguntando = (producto, nivel, cantidad = 1) => {
  if (nivel && nivel.stock > 0 && Number.isFinite(cantidad) && cantidad > 0 && tieneComprasDistintas(nivel)) {
    eleccion.value = { producto, nivel, cantidad, clave: 'auto', error: '' }
    nextTick(() => inputCantidadEleccion.value?.select())
    return false
  }
  return agregarAlCarrito(producto, nivel, cantidad)
}

const cerrarEleccion = () => {
  eleccion.value = null
  // El cursor vuelve al buscador para seguir con el siguiente producto
  nextTick(() => (metodoBusqueda.value === 'codigo' ? inputCodigo.value : inputNombre.value)?.focus())
}

const confirmarEleccion = () => {
  const e = eleccion.value
  if (!e) return
  const cantidad = Number(e.cantidad)
  if (!Number.isFinite(cantidad) || cantidad < 1) {
    e.error = 'Pon una cantidad de 1 o más.'
    return
  }
  if (cantidad > maximoEleccion.value) {
    e.error = capaElegida.value
      ? `De esa compra solo se pueden agregar ${maximoEleccion.value} más. Baja la cantidad o elige otra compra.`
      : `Solo se pueden agregar ${maximoEleccion.value} más de este producto.`
    return
  }
  if (agregarAlCarrito(e.producto, e.nivel, cantidad, capaElegida.value)) cerrarEleccion()
}

// ¿Es el administrador y falta instalar el SQL de las compras por fecha? (el servidor lo avisa en /negocio/config)
const faltaInstalarCompras = computed(() =>
  authStore.isAdmin && negocioStore.funcion('lotes_compra') && negocioStore.config?.funciones?.lotes_compra_instalado === false
)

// `capa` (opcional): la compra de la que se quiere vender. Sin ella, se vende lo más antiguo primero.
// Devuelve true si quedó en el carrito.
const agregarAlCarrito = (producto, nivel, cantidad = 1, capa = null) => {
  if (!nivel || nivel.stock <= 0) {
    alert(`⚠️ No hay stock de "${nivel?.nivel}" para "${producto.nombre}"`)
    return
  }
  if (!Number.isFinite(cantidad) || cantidad <= 0) return
  const tope = capa ? capa.disponible : nivel.stock
  if (cantidad > tope) {
    alert(capa
      ? `⚠️ De esa compra solo quedan ${capa.disponible} ${nivel.nivel}(s).`
      : `⚠️ Stock insuficiente. Disponible: ${nivel.stock} ${nivel.nivel}(s)`)
    return
  }
  const loteId = capa ? capa.lote_id : null
  const yaDelNivel = carrito.value.filter(i => i.nivel_id === nivel.id).reduce((acc, i) => acc + i.cantidad, 0)
  if (yaDelNivel + cantidad > nivel.stock) {
    alert(`⚠️ Stock insuficiente. Disponible: ${nivel.stock}` + (yaDelNivel ? ` (ya tienes ${yaDelNivel} en el carrito)` : ''))
    return
  }

  const index = carrito.value.findIndex(i => i.nivel_id === nivel.id && (i.lote_id ?? null) === loteId)
  if (index !== -1) {
    const nuevaCantidad = carrito.value[index].cantidad + cantidad
    if (nuevaCantidad > tope) {
      alert(capa ? `⚠️ De esa compra solo quedan ${capa.disponible}.` : `⚠️ Stock insuficiente. Disponible: ${nivel.stock}`)
      return
    }
    carrito.value[index].cantidad = nuevaCantidad
    recalcularSubtotal(carrito.value[index])
  } else {
    const capas = nivel.lotes || []
    const item = {
      producto_id: producto.id,
      nivel_id: nivel.id,
      nivelNombre: nivel.nivel,
      codigo: producto.codigo,
      nombre: producto.nombre,
      precio_unitario: nivel.precio_venta,
      precio_lista: nivel.precio_venta,
      precio_compra: capa ? capa.precio_compra : nivel.precio_compra,
      stock_disponible: tope,
      stock_nivel: nivel.stock,
      cantidad: cantidad,
      subtotal: nivel.precio_venta * cantidad,
      // Compras por fecha (solo si el negocio las usa y el producto tiene compras registradas)
      conCompras: capas.length > 0,
      lote_id: capas.length > 0 ? loteId : null,
      lote_fecha: capa ? capa.fecha : null,
      capas: capa ? [] : capas
    }
    if (item.conCompras && !capa) item.precio_compra = costoMasAntiguoPrimero(capas, cantidad, nivel.precio_compra)
    carrito.value.push(item)
  }

  // La búsqueda y su lista se quedan a la vista para seguir agregando los demás productos;
  // lo que se acaba de agregar vuelve a 1 (así un segundo clic no repite la cantidad anterior).
  if (nivel.id in cantidadChip.value) cantidadChip.value[nivel.id] = 1
  if (capa && claveLote(nivel, capa) in cantidadLote.value) cantidadLote.value[claveLote(nivel, capa)] = 1
  volverAlBuscador()
  return true
}

const recalcularSubtotal = (item) => {
  if (!Number.isFinite(item.cantidad) || item.cantidad < 1) item.cantidad = 1
  // Tope: lo que tiene su compra (o el producto) y lo que queda del producto entre todas sus líneas
  const otras = carrito.value.filter(i => i !== item && i.nivel_id === item.nivel_id).reduce((acc, i) => acc + i.cantidad, 0)
  const tope = Math.max(1, Math.min(item.stock_disponible, (item.stock_nivel ?? item.stock_disponible) - otras))
  if (item.cantidad > tope) item.cantidad = tope
  if (item.precio_unitario < 0 || isNaN(item.precio_unitario)) item.precio_unitario = 0
  if (item.conCompras && item.lote_id === null) {
    item.precio_compra = costoMasAntiguoPrimero(item.capas, item.cantidad, item.precio_compra)
  }
  item.subtotal = item.cantidad * item.precio_unitario
}

const eliminarDelCarrito = (index) => carrito.value.splice(index, 1)

const cancelarVenta = () => {
  if (confirm('¿Estás seguro de cancelar esta venta?')) {
    carrito.value = []
    descuento.value = 0
    montoRecibido.value = 0
    notasVenta.value = ''
    ventaOk.value = null
    reiniciarBusqueda()
    clienteSeleccionado.value = null
    esCredito.value = false
    busquedaCliente.value = ''
    promosQuitadas.value = []
  }
}

const procesarVenta = async () => {
  if (!puedeCobrar.value) return
  if (esCredito.value && !puedeVenderCredito.value) {
    alert('⚠️ Este cliente no tiene línea de crédito habilitada')
    return
  }

  procesando.value = true
  try {
    const payload = {
      items: carrito.value.map(item => ({
        producto_id: item.producto_id,
        nivel_id: item.nivel_id,
        cantidad: item.cantidad,
        precio_unitario: item.precio_unitario,
        precio_compra: item.precio_compra,
        subtotal: item.subtotal,
        precio_manual: esPrecioManual(item),
        // De qué compra sale (vacío = lo más antiguo primero; 0 = stock anterior). El servidor lo comprueba.
        lote_id: item.conCompras ? item.lote_id : null
      })),
      metodo_pago: metodoPago.value,
      monto_recibido: montoRecibido.value,
      descuento: descuento.value,
      notas: notasVenta.value || null,
      caja_id: cajaStore.cajaId,
      cliente_id: clienteSeleccionado.value?.id || null,
      es_credito: esCredito.value
    }
    // Con promociones el servidor vuelve a calcular todo; se le dice qué total se veía en pantalla
    if (usaPromos.value) {
      payload.promos_excluidas = promosQuitadas.value.map((p) => p.id)
      payload.total_esperado = Math.round(total.value * 100) / 100
      payload.ahorro_esperado = Math.round((calculo.value?.ahorro_total || 0) * 100) / 100
    }

    const resultado = await posService.procesarVenta(payload)

    ventaOk.value = {
      numero: resultado.numero_venta,
      total: resultado.total,
      cambio: resultado.cambio || 0,
      ahorro: resultado.ahorro_promos || 0
    }

    cajaStore.actualizarVentasHoy(resultado.total)
    ventasHoyCount.value++
    totalHoyMonto.value += resultado.total

    // Genera y descarga la nota de venta automáticamente
    try {
      await posService.descargarPDF(resultado.venta_id)
    } catch (e) {
      console.error('No se pudo generar el PDF automáticamente', e)
    }

    carrito.value = []
    descuento.value = 0
    montoRecibido.value = 0
    notasVenta.value = ''
    clienteSeleccionado.value = null
    esCredito.value = false
    busquedaCliente.value = ''
    promosQuitadas.value = []
    reiniciarBusqueda() // el stock cambió: la lista de la búsqueda ya no es de fiar
    cargarVigentes() // el stock de los productos de las promos cambió

  } catch (e) {
    alert('❌ Error al procesar venta: ' + (e.response?.data?.detail || e.message))
    // Algo cambió desde que se calculó (precio, promoción, stock): se vuelve a calcular lo que se ve
    if (usaPromos.value && [400, 409].includes(e.response?.status)) {
      programarCalculo({ inmediato: true })
      cargarVigentes()
    }
  } finally {
    procesando.value = false
  }
}

onBeforeUnmount(() => {
  clearTimeout(temporizadorCalculo)
  secuenciaCalculo++ // lo que llegue después de salir de la pantalla se descarta
})
</script>