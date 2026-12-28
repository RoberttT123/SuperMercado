<template>
  <div class="p-8 pl-10 max-w-full">
    <div v-if="loading" class="text-center py-4 text-brand font-bold">⏳ Cargando...</div>
    <div v-if="error" class="mb-4 p-3 bg-red-50 border border-red-200 text-red-600 rounded-lg">{{ error }}</div>

    <div class="mb-6 border-b border-brand-soft pb-4">
      <h1 class="text-3xl font-black text-brand mb-1">📦 Inventario</h1>
      <p class="text-gray-500 text-sm">Cada producto se vende en un nivel (Jaba, Caja, etc.) que puede indicar cuántas subclases contiene, solo como referencia.</p>
    </div>

    <div v-if="stockCritico.length > 0" class="mb-6">
      <details class="group bg-brand-bg border border-brand rounded-xl shadow-sm open:bg-white transition-all">
        <summary class="cursor-pointer p-4 font-bold text-brand-dark flex items-center justify-between">
          <span>⚠️ {{ stockCritico.length }} nivel(es) con stock crítico — clic para ver</span>
          <span class="transition group-open:rotate-180">▼</span>
        </summary>
        <div class="p-4 pt-0 space-y-2 border-t border-brand-soft mt-2">
          <div v-for="(item, i) in stockCritico" :key="i"
            class="bg-[#3a1e1e] border-l-4 border-red-500 text-white p-2 px-4 rounded text-sm flex justify-between">
            <span>🔴 <strong>{{ item.nombre }}</strong> — {{ item.nivel }}</span>
            <span>Stock: {{ item.stock }} / Mínimo: {{ item.stock_minimo }}</span>
          </div>
        </div>
      </details>
    </div>

    <div class="mb-6 flex border-b border-gray-200 overflow-x-auto">
      <button @click="activeTab = 'lista'" :class="['whitespace-nowrap py-3 px-6 font-bold text-sm transition-colors', activeTab === 'lista' ? 'text-brand border-b-2 border-brand' : 'text-gray-500 hover:text-gray-700']">📋 Lista</button>
      <button @click="activeTab = 'nuevo'" :class="['whitespace-nowrap py-3 px-6 font-bold text-sm transition-colors', activeTab === 'nuevo' ? 'text-brand border-b-2 border-brand' : 'text-gray-500 hover:text-gray-700']">➕ Nuevo Producto</button>
      <button @click="activeTab = 'editar'" :class="['whitespace-nowrap py-3 px-6 font-bold text-sm transition-colors', activeTab === 'editar' ? 'text-brand border-b-2 border-brand' : 'text-gray-500 hover:text-gray-700']">✏️ Editar / Agregar Nivel</button>
      <button @click="activeTab = 'compra'" :class="['whitespace-nowrap py-3 px-6 font-bold text-sm transition-colors', activeTab === 'compra' ? 'text-brand border-b-2 border-brand' : 'text-gray-500 hover:text-gray-700']">📥 Registrar Compra</button>
    </div>

    <div class="bg-white rounded-2xl p-6 border border-brand-soft shadow-sm mb-10">

      <!-- ══════════════ TAB LISTA ══════════════ -->
      <div v-if="activeTab === 'lista'">
        <div class="flex justify-between items-center mb-1">
          <h2 class="text-lg font-bold text-brand">Todos los Productos</h2>
          <div class="hidden md:flex gap-3 text-xs text-gray-400">
            <span>🧃 Jaba</span><span>📦 Caja</span><span>🥡 Paquete</span><span>🛍️ Bolsa</span><span>🔹 Unidad</span>
          </div>
        </div>
        <p class="text-xs text-gray-400 mb-4">🟢 stock normal · 🔴 stock crítico · ⚪ agotado</p>

        <div class="flex flex-col md:flex-row gap-4 mb-6">
          <input type="text" v-model="filtros.busqueda" placeholder="🔍 Buscar por nombre o código..."
            class="flex-1 px-4 py-2 rounded-lg border border-gray-200 focus:outline-none focus:border-brand">
          <select v-model="filtros.categoria" class="w-full md:w-64 px-4 py-2 rounded-lg border border-gray-200 focus:outline-none focus:border-brand">
            <option value="">— Todas las categorías —</option>
            <option v-for="cat in categorias" :key="cat.id" :value="cat.nombre">{{ cat.nombre }}</option>
          </select>
        </div>

        <div v-if="productosFiltrados.length === 0" class="text-center py-8 text-gray-500 bg-gray-50 rounded-xl border border-gray-200">
          No se encontraron productos.
        </div>

        <div v-else class="overflow-x-auto">
          <table class="w-full text-left border-collapse">
            <thead>
              <tr class="border-b-2 border-gray-100 text-sm text-gray-500">
                <th class="pb-2">Código</th>
                <th class="pb-2">Nombre</th>
                <th class="pb-2">Categoría</th>
                <th class="pb-2 text-center">Nivel</th>
                <th class="pb-2 text-center">Contiene</th>
                <th class="pb-2 text-right">Compra</th>
                <th class="pb-2 text-right">Venta</th>
                <th class="pb-2 text-right">Margen</th>
                <th class="pb-2 text-center">Stock</th>
                <th class="pb-2 text-center">Mín.</th>
                <th class="pb-2 text-center">Estado</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-gray-50">
              <tr v-for="(fila, idx) in filasTabla" :key="fila.productoId + '-' + (fila.nivel ? fila.nivel.id : 'x')"
                :class="['hover:bg-brand-tint/50', fila.primera && idx !== 0 ? 'border-t-2 border-t-gray-200' : '']">
                <td class="py-2 text-xs text-gray-400 font-mono">{{ fila.primera ? fila.codigo : '' }}</td>
                <td class="py-2 font-bold" :class="fila.primera ? 'text-gray-800' : 'text-transparent select-none'">{{ fila.primera ? fila.nombre : '·' }}</td>
                <td class="py-2 text-sm text-gray-500">{{ fila.primera ? (fila.categoria || '—') : '' }}</td>

                <template v-if="fila.nivel">
                  <td class="py-2 text-center text-sm font-bold capitalize">{{ nivelIcono(fila.nivel.nivel) }} {{ fila.nivel.nivel }}</td>
                  <td class="py-2 text-center text-xs text-gray-400 capitalize">
                    {{ fila.nivel.contiene ? `${fila.nivel.cantidad_contenida || '?'} ${fila.nivel.contiene}(s)` : '' }}
                  </td>
                  <td class="py-2 text-right text-sm">Bs. {{ fila.nivel.precio_compra.toFixed(2) }}</td>
                  <td class="py-2 text-right font-bold">Bs. {{ fila.nivel.precio_venta.toFixed(2) }}</td>
                  <td class="py-2 text-right text-sm text-gray-500">{{ calcularMargen(fila.nivel.precio_compra, fila.nivel.precio_venta) }}%</td>
                  <td class="py-2 text-center font-bold"
                    :class="fila.nivel.stock_minimo > 0 && fila.nivel.stock <= fila.nivel.stock_minimo ? 'text-red-600' : ''">
                    {{ fila.nivel.stock }}
                  </td>
                  <td class="py-2 text-center text-sm text-gray-400">{{ fila.nivel.stock_minimo }}</td>
                  <td class="py-2 text-center text-sm">
                    <span v-if="fila.nivel.stock === 0" title="Agotado">⚪</span>
                    <span v-else-if="fila.nivel.stock_minimo > 0 && fila.nivel.stock <= fila.nivel.stock_minimo" title="Stock crítico">🔴</span>
                    <span v-else title="Stock normal">🟢</span>
                  </td>
                </template>
                <template v-else>
                  <td colspan="7" class="py-2 text-xs text-gray-400 italic">Sin niveles de venta — agrégale uno en "Editar / Agregar Nivel"</td>
                </template>
              </tr>
            </tbody>
          </table>
          <p class="text-xs text-gray-400 mt-3">Total: {{ productosFiltrados.length }} productos</p>
        </div>
      </div>

      <!-- ══════════════ TAB NUEVO PRODUCTO ══════════════ -->
      <div v-if="activeTab === 'nuevo'">
        <h2 class="text-lg font-bold text-brand mb-4">Registrar Nuevo Producto</h2>

        <form @submit.prevent="guardarNuevoProducto" class="space-y-6">
          <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label class="block text-sm font-bold text-gray-700 mb-1">📊 Código de barras *</label>
              <input v-model="formNuevo.codigo" type="text" required class="w-full px-4 py-2 rounded-lg border border-gray-200 focus:outline-none focus:border-brand">
            </div>
            <div>
              <label class="block text-sm font-bold text-gray-700 mb-1">📝 Nombre del producto *</label>
              <input v-model="formNuevo.nombre" type="text" required class="w-full px-4 py-2 rounded-lg border border-gray-200 focus:outline-none focus:border-brand">
            </div>
            <div>
              <label class="block text-sm font-bold text-gray-700 mb-1">🏷️ Categoría</label>
              <select v-model="formNuevo.categoria_id" class="w-full px-4 py-2 rounded-lg border border-gray-200 focus:outline-none focus:border-brand">
                <option :value="null">— Sin categoría —</option>
                <option v-for="cat in categorias" :key="cat.id" :value="cat.id">{{ cat.nombre }}</option>
              </select>
            </div>
            <div>
              <label class="block text-sm font-bold text-gray-700 mb-1">📄 Descripción (opcional)</label>
              <input v-model="formNuevo.descripcion" type="text" class="w-full px-4 py-2 rounded-lg border border-gray-200 focus:outline-none focus:border-brand">
            </div>
          </div>

          <div class="bg-blue-50 border border-blue-200 rounded-xl p-4 space-y-4">
            <div class="flex justify-between items-center">
              <div class="text-sm font-black text-blue-700 uppercase">📦 Niveles de venta</div>
              <button type="button" @click="agregarNivelNuevo" class="text-xs bg-blue-600 hover:bg-blue-700 text-white font-bold px-3 py-1.5 rounded-lg">
                + Agregar nivel
              </button>
            </div>
            <p v-if="formNuevo.niveles.length === 0" class="text-xs text-gray-400 italic">Agrega al menos un nivel (ej: Caja, Jaba) para poder vender este producto.</p>

            <div v-for="(n, idx) in formNuevo.niveles" :key="idx" class="bg-white rounded-xl p-4 border border-blue-100 space-y-3">
              <div class="flex justify-between items-center">
                <div>
                  <label class="block text-[10px] font-bold text-gray-500 mb-1">Tipo de nivel</label>
                  <select v-model="n.nivel" class="px-3 py-1.5 border rounded-lg text-sm font-bold capitalize focus:outline-none focus:border-blue-500">
                    <option value="jaba">Jaba</option>
                    <option value="caja">Caja</option>
                    <option value="paquete">Paquete</option>
                    <option value="bolsa">Bolsa</option>
                    <option value="unidad">Unidad</option>
                  </select>
                </div>
                <button type="button" @click="quitarNivelNuevo(idx)" class="text-red-500 hover:text-red-700 text-lg">🗑️</button>
              </div>

              <div v-if="opcionesContiene(n.nivel).length > 0" class="grid grid-cols-2 gap-3 bg-gray-50 p-3 rounded-lg">
                <div>
                  <label class="block text-[10px] font-bold text-gray-500 mb-1">Contiene (opcional)</label>
                  <select v-model="n.contiene" class="w-full px-2 py-1.5 border rounded-lg text-sm capitalize focus:outline-none focus:border-blue-500">
                    <option :value="null">— No especificado —</option>
                    <option v-for="op in opcionesContiene(n.nivel)" :key="op" :value="op">{{ op }}</option>
                  </select>
                </div>
                <div>
                  <label class="block text-[10px] font-bold text-gray-500 mb-1">Cantidad de {{ n.contiene || 'subclase' }}</label>
                  <input v-model.number="n.cantidad_contenida" type="number" min="1"
                    class="w-full px-2 py-1.5 border rounded-lg text-sm text-center focus:outline-none focus:border-blue-500">
                </div>
                <div v-if="n.contiene && n.cantidad_contenida > 0 && n.precio_compra > 0" class="col-span-2 text-xs text-blue-600">
                  💡 Costo de referencia por {{ n.contiene }}: <strong>Bs. {{ (n.precio_compra / n.cantidad_contenida).toFixed(2) }}</strong>
                </div>
              </div>

              <div class="grid grid-cols-2 gap-3">
                <div>
                  <label class="block text-[10px] font-bold text-gray-500 mb-1">Precio compra (por {{ n.nivel }})</label>
                  <input v-model.number="n.precio_compra" type="number" step="0.01" min="0" class="w-full px-2 py-1.5 border rounded-lg text-sm focus:outline-none focus:border-blue-500">
                </div>
                <div>
                  <label class="block text-[10px] font-bold text-gray-500 mb-1">Precio venta (por {{ n.nivel }})</label>
                  <input v-model.number="n.precio_venta" type="number" step="0.01" min="0" class="w-full px-2 py-1.5 border rounded-lg text-sm focus:outline-none focus:border-blue-500">
                </div>
                <div>
                  <label class="block text-[10px] font-bold text-gray-500 mb-1">Stock inicial ({{ n.nivel }})</label>
                  <input v-model.number="n.stock" type="number" min="0" class="w-full px-2 py-1.5 border rounded-lg text-sm focus:outline-none focus:border-blue-500">
                </div>
                <div>
                  <label class="block text-[10px] font-bold text-gray-500 mb-1">Stock mínimo ({{ n.nivel }})</label>
                  <input v-model.number="n.stock_minimo" type="number" min="0" class="w-full px-2 py-1.5 border rounded-lg text-sm focus:outline-none focus:border-blue-500">
                </div>
              </div>
            </div>
          </div>

          <button type="submit" :disabled="loading || formNuevo.niveles.length === 0"
            class="w-full bg-brand hover:bg-brand-dark text-white font-bold py-3 rounded-lg transition-colors text-lg disabled:opacity-50">
            {{ loading ? '⏳ Guardando...' : '✅ Guardar Producto' }}
          </button>
        </form>
      </div>

      <!-- ══════════════ TAB EDITAR / AGREGAR NIVEL ══════════════ -->
      <div v-if="activeTab === 'editar'">
        <h2 class="text-lg font-bold text-brand mb-4">Editar Producto / Agregar Nuevo Nivel</h2>

        <div class="mb-6 space-y-3">
          <input v-model="busquedaEdicion" type="text" placeholder="🔍 Buscar por nombre o código..."
            class="w-full px-4 py-2 rounded-lg border border-gray-200 focus:outline-none focus:border-brand">
          <select v-model="productoAEditarId" @change="cargarDatosEdicion"
            class="w-full px-4 py-2 rounded-lg border border-gray-200 focus:outline-none focus:border-brand">
            <option :value="null">-- Selecciona un producto ({{ productosFiltradosParaEditar.length }} encontrados) --</option>
            <option v-for="p in productosFiltradosParaEditar" :key="p.id" :value="p.id">{{ p.codigo }} — {{ p.nombre }}</option>
          </select>
        </div>

        <div v-if="formEditar" class="border-t border-gray-100 pt-6 space-y-6">
          <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label class="block text-sm font-bold text-gray-700 mb-1">Nombre</label>
              <input v-model="formEditar.nombre" type="text" class="w-full px-4 py-2 rounded-lg border border-gray-200 focus:outline-none focus:border-brand">
            </div>
            <div>
              <label class="block text-sm font-bold text-gray-700 mb-1">Categoría</label>
              <select v-model="formEditar.categoria_id" class="w-full px-4 py-2 rounded-lg border border-gray-200 focus:outline-none focus:border-brand">
                <option :value="null">— Sin categoría —</option>
                <option v-for="cat in categorias" :key="cat.id" :value="cat.id">{{ cat.nombre }}</option>
              </select>
            </div>
            <div class="md:col-span-2">
              <label class="block text-sm font-bold text-gray-700 mb-1">Descripción</label>
              <input v-model="formEditar.descripcion" type="text" class="w-full px-4 py-2 rounded-lg border border-gray-200 focus:outline-none focus:border-brand">
            </div>
          </div>

          <div class="bg-blue-50 border border-blue-200 rounded-xl p-4 space-y-3">
            <div class="text-sm font-black text-blue-700 uppercase">📦 Niveles existentes de este producto</div>

            <div v-for="n in formEditar.niveles" :key="n.id" class="bg-white rounded-xl p-3 border border-blue-100 space-y-2">
              <div class="flex justify-between items-center">
                <div class="text-sm font-bold capitalize text-gray-700">
                  {{ nivelIcono(n.nivel) }} {{ n.nivel }}
                  <span v-if="n.contiene" class="text-xs font-normal text-gray-400">(contiene {{ n.contiene }})</span>
                </div>
                <button type="button" @click="eliminarNivelExistente(n)" class="text-red-500 hover:text-red-700 text-xs font-bold px-2" title="Eliminar este nivel">
                  🗑️ Eliminar
                </button>
              </div>
              <div class="grid grid-cols-2 md:grid-cols-5 gap-2">
                <div v-if="n.contiene">
                  <label class="block text-[10px] font-bold text-gray-500 mb-1">Cantidad de {{ n.contiene }}</label>
                  <input v-model.number="n.cantidad_contenida" type="number" min="1" class="w-full px-2 py-1.5 border rounded-lg text-sm focus:outline-none focus:border-blue-500">
                </div>
                <div>
                  <label class="block text-[10px] font-bold text-gray-500 mb-1">Precio compra</label>
                  <input v-model.number="n.precio_compra" type="number" step="0.01" min="0" class="w-full px-2 py-1.5 border rounded-lg text-sm focus:outline-none focus:border-blue-500">
                </div>
                <div>
                  <label class="block text-[10px] font-bold text-gray-500 mb-1">Precio venta</label>
                  <input v-model.number="n.precio_venta" type="number" step="0.01" min="0" class="w-full px-2 py-1.5 border rounded-lg text-sm focus:outline-none focus:border-blue-500">
                </div>
                <div>
                  <label class="block text-[10px] font-bold text-gray-500 mb-1">Stock actual</label>
                  <input v-model.number="n.stock" type="number" min="0" class="w-full px-2 py-1.5 border rounded-lg text-sm focus:outline-none focus:border-blue-500">
                </div>
                <div>
                  <label class="block text-[10px] font-bold text-gray-500 mb-1">Stock mínimo</label>
                  <input v-model.number="n.stock_minimo" type="number" min="0" class="w-full px-2 py-1.5 border rounded-lg text-sm focus:outline-none focus:border-blue-500">
                </div>
              </div>
            </div>
            <p v-if="formEditar.niveles.length === 0" class="text-xs text-gray-400 italic">Este producto aún no tiene niveles. Agrega uno abajo.</p>
          </div>

          <div class="bg-green-50 border border-green-200 rounded-xl p-4 space-y-3">
            <div class="text-sm font-black text-green-700 uppercase">➕ Agregar nuevo nivel a este producto</div>

            <div class="bg-white rounded-xl p-4 border border-green-100 space-y-3">
              <div>
                <label class="block text-[10px] font-bold text-gray-500 mb-1">Tipo de nivel</label>
                <select v-model="nuevoNivelEditar.nivel" class="px-3 py-1.5 border rounded-lg text-sm font-bold capitalize focus:outline-none focus:border-green-500">
                  <option value="jaba">Jaba</option>
                  <option value="caja">Caja</option>
                  <option value="paquete">Paquete</option>
                  <option value="bolsa">Bolsa</option>
                  <option value="unidad">Unidad</option>
                </select>
              </div>

              <div v-if="opcionesContiene(nuevoNivelEditar.nivel).length > 0" class="grid grid-cols-2 gap-3 bg-gray-50 p-3 rounded-lg">
                <div>
                  <label class="block text-[10px] font-bold text-gray-500 mb-1">Contiene (opcional)</label>
                  <select v-model="nuevoNivelEditar.contiene" class="w-full px-2 py-1.5 border rounded-lg text-sm capitalize focus:outline-none focus:border-green-500">
                    <option :value="null">— No especificado —</option>
                    <option v-for="op in opcionesContiene(nuevoNivelEditar.nivel)" :key="op" :value="op">{{ op }}</option>
                  </select>
                </div>
                <div>
                  <label class="block text-[10px] font-bold text-gray-500 mb-1">Cantidad de {{ nuevoNivelEditar.contiene || 'subclase' }}</label>
                  <input v-model.number="nuevoNivelEditar.cantidad_contenida" type="number" min="1" class="w-full px-2 py-1.5 border rounded-lg text-sm text-center focus:outline-none focus:border-green-500">
                </div>
                <div v-if="nuevoNivelEditar.contiene && nuevoNivelEditar.cantidad_contenida > 0 && nuevoNivelEditar.precio_compra > 0" class="col-span-2 text-xs text-green-700">
                  💡 Costo de referencia por {{ nuevoNivelEditar.contiene }}: <strong>Bs. {{ (nuevoNivelEditar.precio_compra / nuevoNivelEditar.cantidad_contenida).toFixed(2) }}</strong>
                </div>
              </div>

              <div class="grid grid-cols-2 gap-3">
                <div>
                  <label class="block text-[10px] font-bold text-gray-500 mb-1">Precio compra</label>
                  <input v-model.number="nuevoNivelEditar.precio_compra" type="number" step="0.01" min="0" class="w-full px-2 py-1.5 border rounded-lg text-sm focus:outline-none focus:border-green-500">
                </div>
                <div>
                  <label class="block text-[10px] font-bold text-gray-500 mb-1">Precio venta</label>
                  <input v-model.number="nuevoNivelEditar.precio_venta" type="number" step="0.01" min="0" class="w-full px-2 py-1.5 border rounded-lg text-sm focus:outline-none focus:border-green-500">
                </div>
                <div>
                  <label class="block text-[10px] font-bold text-gray-500 mb-1">Stock inicial</label>
                  <input v-model.number="nuevoNivelEditar.stock" type="number" min="0" class="w-full px-2 py-1.5 border rounded-lg text-sm focus:outline-none focus:border-green-500">
                </div>
                <div>
                  <label class="block text-[10px] font-bold text-gray-500 mb-1">Stock mínimo</label>
                  <input v-model.number="nuevoNivelEditar.stock_minimo" type="number" min="0" class="w-full px-2 py-1.5 border rounded-lg text-sm focus:outline-none focus:border-green-500">
                </div>
              </div>
              <button type="button" @click="agregarNivelAProductoExistente"
                class="w-full bg-green-600 hover:bg-green-700 text-white font-bold py-2 rounded-lg text-sm">
                + Agregar este nivel al producto
              </button>
            </div>
          </div>

          <button @click="actualizarProducto" :disabled="loading"
            class="w-full bg-brand hover:bg-brand-dark text-white font-bold py-3 rounded-lg transition-colors disabled:opacity-50">
            {{ loading ? '⏳ Guardando...' : '💾 Guardar todos los cambios' }}
          </button>
        </div>

        <div v-else class="text-center py-8 text-gray-500 bg-gray-50 rounded-xl border border-gray-200">
          Selecciona un producto para editarlo o agregarle un nivel nuevo.
        </div>
      </div>

      <!-- ══════════════ TAB REGISTRAR COMPRA ══════════════ -->
      <div v-if="activeTab === 'compra'">
        <h2 class="text-lg font-bold text-brand mb-1">📥 Registrar Compra</h2>
        <p class="text-sm text-gray-500 mb-6">Indica en qué nivel recibiste la mercadería. Cada compra se guarda con su fecha y su precio de compra.</p>

        <div v-if="mensajeCompra" data-testid="mensaje-compra" role="status"
          :class="['mb-6 p-4 rounded-xl border flex items-start justify-between gap-3', mensajeCompra.aviso ? 'bg-amber-50 border-amber-300 text-amber-900' : 'bg-green-50 border-green-300 text-green-800']">
          <div>
            <div class="font-bold">{{ mensajeCompra.texto }}</div>
            <div v-if="mensajeCompra.aviso" class="text-sm mt-1">⚠️ {{ mensajeCompra.aviso }}</div>
          </div>
          <button type="button" @click="mensajeCompra = null" class="text-lg leading-none font-bold opacity-60 hover:opacity-100" aria-label="Cerrar aviso">✕</button>
        </div>

        <div class="mb-6 bg-gray-50 p-4 rounded-xl border border-gray-200">
          <label class="block text-sm font-bold text-gray-700 mb-1">🏭 Proveedor</label>
          <select v-model="proveedorId" class="w-full px-4 py-2 rounded-lg border border-gray-200 focus:outline-none focus:border-brand">
            <option :value="null">— Sin proveedor especificado —</option>
            <option v-for="p in proveedores" :key="p.id" :value="p.id">{{ p.nombre }}</option>
          </select>
        </div>

        <div class="bg-gray-50 p-4 rounded-xl border border-gray-200 mb-4 space-y-3">
          <div class="relative">
            <label for="buscar-producto-compra" class="block text-sm font-bold text-gray-700 mb-2">📊 Producto</label>

            <!-- Ya elegido -->
            <div v-if="productoSeleccionadoCompra" data-testid="producto-elegido"
              class="flex items-center justify-between gap-3 px-4 py-2 rounded-lg border-2 border-brand bg-white">
              <div class="min-w-0">
                <div class="font-bold text-gray-800 truncate">{{ productoSeleccionadoCompra.nombre }}</div>
                <div class="text-xs text-gray-400 font-mono">{{ productoSeleccionadoCompra.codigo }}</div>
              </div>
              <button type="button" @click="cambiarProductoCompra" class="shrink-0 text-sm font-bold text-brand hover:text-brand-dark">✕ Cambiar</button>
            </div>

            <!-- Buscador -->
            <template v-else>
              <input id="buscar-producto-compra" ref="inputBuscarCompra" v-model="busquedaCompra" type="text" autocomplete="off"
                role="combobox" aria-autocomplete="list" :aria-expanded="listaCompraAbierta" aria-controls="lista-productos-compra"
                placeholder="🔍 Escribe el nombre o el código del producto (o escanéalo)..."
                @click="abrirListaCompra" @input="abrirListaCompra" @blur="cerrarListaCompra"
                @keydown.down.prevent="moverResaltado(1)" @keydown.up.prevent="moverResaltado(-1)"
                @keydown.enter.prevent="elegirResaltadoCompra" @keydown.esc="listaCompraAbierta = false"
                class="w-full px-4 py-2 rounded-lg border border-gray-200 focus:outline-none focus:border-brand">
              <ul v-if="listaCompraAbierta" id="lista-productos-compra" ref="listaCompraRef" role="listbox" data-testid="lista-productos-compra"
                class="absolute z-20 left-0 right-0 mt-1 bg-white border border-gray-200 rounded-xl shadow-lg max-h-80 overflow-y-auto">
                <li v-for="(p, i) in resultadosCompra" :key="p.id" role="option" :aria-selected="i === indiceResaltado" :data-codigo="p.codigo"
                  @mousedown.prevent="elegirProductoCompra(p)" @mousemove="indiceResaltado = i"
                  :class="['px-4 py-2 cursor-pointer border-b border-gray-50 last:border-0', i === indiceResaltado ? 'bg-brand-bg' : '']">
                  <div class="flex items-baseline justify-between gap-3">
                    <span class="font-bold text-gray-800">{{ p.nombre }}</span>
                    <span class="text-xs font-mono text-gray-400 shrink-0">{{ p.codigo }}</span>
                  </div>
                  <div class="text-xs text-gray-500">
                    <span v-if="p.categoria" class="mr-2 capitalize">{{ p.categoria }} ·</span>
                    <span v-for="(n, k) in (p.niveles || [])" :key="n.id">{{ k ? ' · ' : '' }}<span class="capitalize">{{ n.nivel }}</span>: {{ n.stock }}</span>
                    <span v-if="!(p.niveles || []).length">sin niveles</span>
                  </div>
                </li>
                <li v-if="resultadosCompra.length === 0" class="px-4 py-3 text-sm text-gray-500">No hay productos con «{{ busquedaCompra }}».</li>
                <li v-if="hayMasResultadosCompra" class="px-4 py-2 text-xs text-gray-400 bg-gray-50">Se muestran los primeros {{ LIMITE_LISTA_COMPRA }}: sigue escribiendo para encontrar el tuyo.</li>
              </ul>
            </template>
          </div>

          <div v-if="productoSeleccionadoCompra">
            <label class="block text-sm font-bold text-gray-700 mb-2">📦 Nivel recibido</label>
            <select ref="selectNivelCompra" v-model="compraTemp.nivelId" data-testid="nivel-compra"
              class="w-full px-4 py-2 rounded-lg border border-gray-200 focus:outline-none focus:border-brand">
              <option :value="null">-- Seleccionar nivel --</option>
              <option v-for="n in productoSeleccionadoCompra.niveles" :key="n.id" :value="n.id" class="capitalize">
                {{ n.nivel }} (stock actual: {{ n.stock }})
              </option>
            </select>
          </div>
        </div>

        <div v-if="compraTemp.nivelId" class="mb-6 bg-white border border-gray-200 rounded-xl p-5 space-y-4">
          <!-- Cómo se compró las veces anteriores -->
          <div v-if="historialNivel.compras.length" data-testid="compras-anteriores" class="rounded-xl border border-amber-200 bg-amber-50 p-4">
            <div class="flex flex-wrap items-center justify-between gap-2 mb-2">
              <h4 class="text-sm font-bold text-amber-900">📅 Compras anteriores de este producto</h4>
              <button type="button" @click="compraTemp.precio = ultimaCompra.precio_compra" data-testid="usar-ultimo-precio"
                class="text-xs font-bold text-brand hover:text-brand-dark underline">Usar el último precio (Bs. {{ ultimaCompra.precio_compra.toFixed(2) }})</button>
            </div>
            <table class="w-full text-xs">
              <thead>
                <tr class="text-amber-800 text-left">
                  <th class="py-1 font-bold">Fecha</th><th class="py-1 font-bold text-right">Precio de compra</th>
                  <th class="py-1 font-bold text-right">Compraste</th><th class="py-1 font-bold text-right">Quedan</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="c in historialNivel.compras" :key="c.lote_id" class="border-t border-amber-100 text-gray-700">
                  <td class="py-1">{{ formatoDia(c.fecha) }}<span v-if="c.proveedor" class="text-gray-400"> · {{ c.proveedor }}</span></td>
                  <td class="py-1 text-right font-bold">Bs. {{ c.precio_compra.toFixed(2) }}</td>
                  <td class="py-1 text-right">{{ c.cantidad }}</td>
                  <td class="py-1 text-right">{{ c.disponible }}</td>
                </tr>
              </tbody>
            </table>
          </div>

          <div class="grid grid-cols-2 gap-4">
            <div>
              <label class="block text-sm font-bold text-gray-700 mb-1">Cantidad</label>
              <input ref="inputCantidadCompra" v-model.number="compraTemp.cantidad" type="number" min="1" step="1" data-testid="cantidad-compra"
                class="w-full px-4 py-3 rounded-xl border-2 border-gray-300 focus:outline-none focus:border-brand text-center font-black text-xl">
            </div>
            <div>
              <label class="block text-sm font-bold text-gray-700 mb-1">Precio compra (Bs.)</label>
              <input v-model.number="compraTemp.precio" type="number" step="0.01" min="0" data-testid="precio-compra"
                class="w-full px-4 py-3 rounded-xl border-2 border-gray-200 focus:outline-none focus:border-brand">
              <p v-if="comparacionPrecio" :class="['text-xs mt-1 font-bold', comparacionPrecio.sube ? 'text-red-600' : 'text-green-700']" data-testid="comparacion-precio">
                {{ comparacionPrecio.texto }}
              </p>
            </div>
          </div>
          <div class="bg-gray-700 text-white rounded-xl p-3 flex justify-between items-center">
            <span class="font-bold">Subtotal</span>
            <span class="font-black text-xl">Bs. {{ subtotalCompraTemp.toFixed(2) }}</span>
          </div>
          <p v-if="errorAgregar" class="text-sm font-bold text-red-600" data-testid="error-agregar">{{ errorAgregar }}</p>
          <button @click="agregarAlCarritoCompra" data-testid="agregar-carrito-compra" class="w-full bg-gray-800 hover:bg-black text-white font-bold py-3 rounded-xl">
            ➕ Agregar al carrito
          </button>
        </div>

        <div v-if="carritoCompra.length > 0">
          <h3 class="font-bold text-gray-700 mb-3">🛒 Carrito de Compra</h3>
          <div class="border border-gray-200 rounded-xl overflow-hidden mb-4">
            <div v-for="(item, index) in carritoCompra" :key="index" class="flex items-center justify-between p-3 border-b border-gray-100 last:border-0 hover:bg-gray-50">
              <div class="flex-1">
                <div class="font-medium text-sm">{{ item.nombre }}</div>
                <div class="text-xs text-gray-400">{{ item.cantidad }} <span class="capitalize">{{ item.nivelNombre }}</span>(s) × Bs. {{ item.precio_unitario.toFixed(2) }}</div>
              </div>
              <div class="w-32 text-right font-bold">Bs. {{ item.subtotal.toFixed(2) }}</div>
              <button @click="carritoCompra.splice(index, 1)" class="text-red-500 hover:text-red-700 font-bold px-2">🗑️</button>
            </div>
          </div>
          <div class="text-right text-xl font-black mb-6">Total: Bs. {{ totalCarritoCompra.toFixed(2) }}</div>
          <input v-model="notasCompra" type="text" placeholder="Notas (factura, referencia...)"
            class="w-full px-4 py-2 mb-6 rounded-lg border border-gray-200 focus:outline-none focus:border-brand">
          <div class="flex gap-4">
            <button @click="pedirConfirmacion" :disabled="loading" data-testid="registrar-compra" class="flex-1 bg-brand hover:bg-brand-dark text-white font-bold py-3 rounded-lg disabled:opacity-50">
              ✅ Registrar Compra
            </button>
            <button @click="carritoCompra = []" class="flex-1 bg-gray-100 hover:bg-gray-200 text-gray-700 font-bold py-3 rounded-lg">🗑️ Limpiar</button>
          </div>
        </div>
      </div>

    </div>

    <!-- Ventana de confirmación al registrar una compra -->
    <div v-if="mostrarConfirmacion" data-testid="modal-confirmar-compra" role="dialog" aria-modal="true" aria-labelledby="titulo-confirmar-compra"
      class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50" @click.self="cancelarConfirmacion">
      <div class="bg-white rounded-2xl shadow-2xl w-full max-w-lg max-h-[90vh] flex flex-col">
        <div class="p-5 border-b border-gray-100">
          <h3 id="titulo-confirmar-compra" class="text-xl font-black text-brand">¿Registrar esta compra?</h3>
          <p class="text-sm text-gray-500 mt-1">Revisa los datos. Al confirmar, la mercadería se suma al stock y la compra queda guardada con la fecha de hoy y estos precios de compra.</p>
        </div>

        <div class="p-5 overflow-y-auto space-y-4">
          <div class="text-sm"><span class="font-bold text-gray-700">🏭 Proveedor:</span> {{ nombreProveedorCompra }}</div>

          <div class="border border-gray-200 rounded-xl overflow-hidden">
            <div v-for="(item, index) in carritoCompra" :key="index" class="flex items-center justify-between gap-3 p-3 border-b border-gray-100 last:border-0 text-sm">
              <div class="min-w-0">
                <div class="font-bold text-gray-800 truncate">{{ item.nombre }}</div>
                <div class="text-xs text-gray-500">{{ item.cantidad }} <span class="capitalize">{{ item.nivelNombre }}</span>(s) × Bs. {{ item.precio_unitario.toFixed(2) }}</div>
              </div>
              <div class="font-bold shrink-0">Bs. {{ item.subtotal.toFixed(2) }}</div>
            </div>
          </div>

          <div class="flex justify-between items-center bg-gray-700 text-white rounded-xl p-3">
            <span class="font-bold">Total a registrar</span>
            <span class="font-black text-xl" data-testid="total-confirmacion">Bs. {{ totalCarritoCompra.toFixed(2) }}</span>
          </div>

          <div v-if="notasCompra" class="text-sm text-gray-600"><span class="font-bold">📝 Notas:</span> {{ notasCompra }}</div>
          <div v-if="itemsConPrecioCero.length" class="text-sm bg-amber-50 border border-amber-300 text-amber-900 rounded-lg p-3" data-testid="aviso-precio-cero">
            ⚠️ {{ itemsConPrecioCero.length === 1 ? 'Un producto tiene' : itemsConPrecioCero.length + ' productos tienen' }} precio de compra Bs. 0.00. ¿Es correcto?
          </div>
          <div v-if="errorConfirmacion" class="text-sm bg-red-50 border border-red-200 text-red-700 rounded-lg p-3" data-testid="error-confirmacion">{{ errorConfirmacion }}</div>
        </div>

        <div class="p-5 border-t border-gray-100 flex gap-3">
          <button ref="botonConfirmarCompra" type="button" @click="registrarCompra" :disabled="loading" data-testid="confirmar-compra"
            class="flex-1 bg-brand hover:bg-brand-dark text-white font-bold py-3 rounded-lg disabled:opacity-50">
            {{ loading ? '⏳ Registrando...' : '✅ Sí, registrar compra' }}
          </button>
          <button type="button" @click="cancelarConfirmacion" :disabled="loading" data-testid="cancelar-compra"
            class="flex-1 bg-gray-100 hover:bg-gray-200 text-gray-700 font-bold py-3 rounded-lg disabled:opacity-50">Cancelar</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount, nextTick, watch } from 'vue'
import inventarioService from '@/services/inventarioService'
import { formatoDia } from '@/lib/fechas'

const activeTab = ref('lista')
const loading = ref(false)
const error = ref(null)
const categorias = ref([])
const productos = ref([])
const proveedores = ref([])
const proveedorId = ref(null)

onMounted(async () => {
  window.addEventListener('keydown', alTeclear)
  await cargarDatos()
})
onBeforeUnmount(() => window.removeEventListener('keydown', alTeclear))

const cargarDatos = async () => {
  loading.value = true
  error.value = null
  try {
    const [prods, cats, provs] = await Promise.all([
      inventarioService.getProductos(),
      inventarioService.getCategorias(),
      inventarioService.getProveedores()
    ])
    productos.value = prods
    categorias.value = cats
    proveedores.value = provs.filter(p => p.activo)
  } catch (e) {
    error.value = 'Error al cargar datos.'
    console.error(e)
  } finally {
    loading.value = false
  }
}

const opcionesContiene = (nivel) => {
  if (nivel === 'jaba') return ['caja', 'paquete', 'bolsa']
  if (nivel === 'caja') return ['paquete', 'bolsa', 'caja']
  return []
}

const nivelIcono = (nivel) => ({
  jaba: '🧃', caja: '📦', paquete: '🥡', bolsa: '🛍️', unidad: '🔹'
}[nivel] || '📦')

const calcularMargen = (compra, venta) => {
  if (!compra || compra === 0) return 100.0
  return (((venta - compra) / compra) * 100).toFixed(1)
}

// ── FILTROS / LISTA ─────────────────────────────────────────────
const filtros = ref({ busqueda: '', categoria: '' })
const productosFiltrados = computed(() =>
  productos.value.filter(p => {
    const coincideBusqueda = p.nombre.toLowerCase().includes(filtros.value.busqueda.toLowerCase()) || p.codigo.includes(filtros.value.busqueda)
    const coincideCategoria = filtros.value.categoria === '' || p.categoria === filtros.value.categoria
    return coincideBusqueda && coincideCategoria
  })
)

const filasTabla = computed(() => {
  const filas = []
  productosFiltrados.value.forEach(p => {
    const niveles = (p.niveles && p.niveles.length > 0) ? p.niveles : [null]
    niveles.forEach((n, i) => {
      filas.push({ productoId: p.id, primera: i === 0, codigo: p.codigo, nombre: p.nombre, categoria: p.categoria, nivel: n })
    })
  })
  return filas
})

const stockCritico = computed(() => {
  const items = []
  productos.value.forEach(p => {
    ;(p.niveles || []).forEach(n => {
      if (n.stock_minimo > 0 && n.stock <= n.stock_minimo) {
        items.push({ nombre: p.nombre, nivel: n.nivel, stock: n.stock, stock_minimo: n.stock_minimo })
      }
    })
  })
  return items
})

// ── NUEVO PRODUCTO ────────────────────────────────────────────────
const nivelVacio = () => ({ nivel: 'caja', contiene: null, cantidad_contenida: null, precio_compra: 0, precio_venta: 0, stock: 0, stock_minimo: 0 })

const formNuevo = ref({ codigo: '', nombre: '', categoria_id: null, descripcion: '', niveles: [nivelVacio()] })

const agregarNivelNuevo = () => formNuevo.value.niveles.push(nivelVacio())
const quitarNivelNuevo = (idx) => formNuevo.value.niveles.splice(idx, 1)

const guardarNuevoProducto = async () => {
  loading.value = true
  try {
    await inventarioService.crearProducto(formNuevo.value)
    alert(`✅ Producto "${formNuevo.value.nombre}" guardado con ${formNuevo.value.niveles.length} nivel(es).`)
    formNuevo.value = { codigo: '', nombre: '', categoria_id: null, descripcion: '', niveles: [nivelVacio()] }
    await cargarDatos()
    activeTab.value = 'lista'
  } catch (e) {
    alert('❌ Error al guardar: ' + (e.response?.data?.detail || e.message))
  } finally {
    loading.value = false
  }
}

// ── EDITAR / AGREGAR NIVEL ──────────────────────────────────────
const productoAEditarId = ref(null)
const formEditar = ref(null)
const busquedaEdicion = ref('')
const nuevoNivelEditar = ref(nivelVacio())

const productosFiltradosParaEditar = computed(() => {
  const term = busquedaEdicion.value.toLowerCase()
  return productos.value.filter(p => p.nombre.toLowerCase().includes(term) || p.codigo.toLowerCase().includes(term))
})

const cargarDatosEdicion = () => {
  if (!productoAEditarId.value) { formEditar.value = null; return }
  const prod = productos.value.find(p => p.id === productoAEditarId.value)
  if (prod) formEditar.value = { ...prod, niveles: JSON.parse(JSON.stringify(prod.niveles || [])) }
  nuevoNivelEditar.value = nivelVacio()
}

const actualizarProducto = async () => {
  loading.value = true
  try {
    await inventarioService.actualizarProducto(formEditar.value.id, {
      nombre: formEditar.value.nombre,
      categoria_id: formEditar.value.categoria_id,
      descripcion: formEditar.value.descripcion
    })
    await Promise.all(formEditar.value.niveles.map(n => inventarioService.editarNivel(n.id, {
      contiene: n.contiene, cantidad_contenida: n.cantidad_contenida,
      precio_compra: n.precio_compra, precio_venta: n.precio_venta,
      stock: n.stock, stock_minimo: n.stock_minimo
    })))
    alert(`✅ "${formEditar.value.nombre}" actualizado`)
    await cargarDatos()
    cargarDatosEdicion()
  } catch (e) {
    alert('❌ Error al actualizar: ' + (e.response?.data?.detail || e.message))
  } finally {
    loading.value = false
  }
}

const agregarNivelAProductoExistente = async () => {
  try {
    await inventarioService.agregarNivel(formEditar.value.id, nuevoNivelEditar.value)
    alert(`✅ Nivel "${nuevoNivelEditar.value.nivel}" agregado`)
    nuevoNivelEditar.value = nivelVacio()
    await cargarDatos()
    cargarDatosEdicion()
  } catch (e) {
    alert('❌ Error al agregar nivel: ' + (e.response?.data?.detail || e.message))
  }
}

const eliminarNivelExistente = async (nivel) => {
  if (!confirm(`¿Eliminar el nivel "${nivel.nivel}" de "${formEditar.value.nombre}"? No se puede deshacer.`)) return
  try {
    await inventarioService.eliminarNivel(nivel.id)
    await cargarDatos()
    cargarDatosEdicion()
  } catch (e) {
    alert('❌ Error al eliminar nivel: ' + (e.response?.data?.detail || e.message))
  }
}

// ── COMPRAS ───────────────────────────────────────────────────────
const compraTemp = ref({ productoId: null, nivelId: null, cantidad: 1, precio: 0 })
const carritoCompra = ref([])
const notasCompra = ref('')
const errorAgregar = ref('')
const mensajeCompra = ref(null)

const productoSeleccionadoCompra = computed(() => productos.value.find(p => p.id === compraTemp.value.productoId) || null)

// Buscador de producto (por nombre, código o categoría; sin importar mayúsculas ni tildes)
const LIMITE_LISTA_COMPRA = 30
const busquedaCompra = ref('')
const listaCompraAbierta = ref(false)
const indiceResaltado = ref(0)
const inputBuscarCompra = ref(null)
const inputCantidadCompra = ref(null)
const selectNivelCompra = ref(null)
const listaCompraRef = ref(null)

const normalizar = (t) => String(t ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim()

const coincidenciasCompra = computed(() => {
  const palabras = normalizar(busquedaCompra.value).split(/\s+/).filter(Boolean)
  const activos = productos.value.filter(p => p.activo !== false)
  if (!palabras.length) return [...activos].sort((a, b) => a.nombre.localeCompare(b.nombre, 'es'))
  const puntaje = (p) => {
    const cod = normalizar(p.codigo), nom = normalizar(p.nombre), q = palabras.join(' ')
    if (cod === q) return 0
    if (cod.startsWith(q)) return 1
    if (nom.startsWith(q)) return 2
    return 3
  }
  return activos
    .filter(p => {
      const texto = normalizar(`${p.codigo} ${p.nombre} ${p.categoria || ''}`)
      return palabras.every(w => texto.includes(w))
    })
    .sort((a, b) => puntaje(a) - puntaje(b) || a.nombre.localeCompare(b.nombre, 'es'))
})
const resultadosCompra = computed(() => coincidenciasCompra.value.slice(0, LIMITE_LISTA_COMPRA))
const hayMasResultadosCompra = computed(() => coincidenciasCompra.value.length > LIMITE_LISTA_COMPRA)

const abrirListaCompra = () => { listaCompraAbierta.value = true; indiceResaltado.value = 0 }
const cerrarListaCompra = () => { listaCompraAbierta.value = false }

const moverResaltado = (paso) => {
  if (!listaCompraAbierta.value) { listaCompraAbierta.value = true; return }
  const total = resultadosCompra.value.length
  if (!total) return
  indiceResaltado.value = (indiceResaltado.value + paso + total) % total
  nextTick(() => listaCompraRef.value?.children[indiceResaltado.value]?.scrollIntoView({ block: 'nearest' }))
}

const elegirResaltadoCompra = () => {
  const q = normalizar(busquedaCompra.value)
  // Un código escaneado (o escrito completo) elige ese producto aunque no sea el resaltado
  const exacto = q && resultadosCompra.value.find(p => normalizar(p.codigo) === q)
  const elegido = exacto || resultadosCompra.value[indiceResaltado.value]
  if (elegido) elegirProductoCompra(elegido)
}

const elegirProductoCompra = (p) => {
  compraTemp.value = { productoId: p.id, nivelId: null, cantidad: 1, precio: 0 }
  busquedaCompra.value = ''
  listaCompraAbierta.value = false
  errorAgregar.value = ''
  // Si el producto tiene un solo nivel, ya queda elegido
  const niveles = p.niveles || []
  if (niveles.length === 1) compraTemp.value.nivelId = niveles[0].id
  nextTick(() => (niveles.length === 1 ? inputCantidadCompra.value : selectNivelCompra.value)?.focus())
}

const cambiarProductoCompra = () => {
  compraTemp.value = { productoId: null, nivelId: null, cantidad: 1, precio: 0 }
  errorAgregar.value = ''
  nextTick(() => inputBuscarCompra.value?.focus())
}

// Cómo se compró las veces anteriores (solo si el negocio guarda las compras por fecha)
const historialNivel = ref({ activo: false, compras: [] })
let consultaHistorial = 0
watch(() => compraTemp.value.nivelId, async (nivelId) => {
  const esta = ++consultaHistorial
  historialNivel.value = { activo: false, compras: [] }
  if (!nivelId) return
  try {
    const r = await inventarioService.getComprasDelNivel(nivelId, 6)
    if (esta === consultaHistorial) historialNivel.value = { activo: !!r.activo, compras: r.compras || [] }
  } catch (e) {
    console.error(e)   // el historial es solo una ayuda: si falla, se puede comprar igual
  }
})
const ultimaCompra = computed(() => historialNivel.value.compras[0] || null)

const comparacionPrecio = computed(() => {
  const u = ultimaCompra.value, p = compraTemp.value.precio
  if (!u || typeof p !== 'number' || !Number.isFinite(p) || p <= 0 || u.precio_compra <= 0) return null
  const dif = Math.round((p - u.precio_compra) * 100) / 100
  if (dif === 0) return { sube: false, texto: 'Igual que la última compra' }
  const pct = Math.abs(dif / u.precio_compra * 100).toFixed(0)
  return dif > 0
    ? { sube: true, texto: `▲ Bs. ${dif.toFixed(2)} más que la última compra (+${pct}%)` }
    : { sube: false, texto: `▼ Bs. ${Math.abs(dif).toFixed(2)} menos que la última compra (-${pct}%)` }
})

const redondear2 = (n) => Math.round(n * 100) / 100
const subtotalCompraTemp = computed(() => {
  const c = Number(compraTemp.value.cantidad), p = Number(compraTemp.value.precio)
  return Number.isFinite(c) && Number.isFinite(p) ? redondear2(c * p) : 0
})

const agregarAlCarritoCompra = () => {
  errorAgregar.value = ''
  const prod = productoSeleccionadoCompra.value
  const nivel = prod?.niveles.find(n => n.id === compraTemp.value.nivelId)
  if (!prod || !nivel) return
  const { cantidad, precio } = compraTemp.value
  if (!Number.isInteger(cantidad) || cantidad < 1) { errorAgregar.value = 'La cantidad debe ser un número entero de 1 o más.'; return }
  if (typeof precio !== 'number' || !Number.isFinite(precio) || precio < 0) { errorAgregar.value = 'Escribe el precio de compra (puede ser 0 si fue un regalo).'; return }

  carritoCompra.value.push({
    nivelId: nivel.id, nombre: prod.nombre, nivelNombre: nivel.nivel,
    cantidad, precio_unitario: precio, subtotal: redondear2(cantidad * precio)
  })
  compraTemp.value = { productoId: null, nivelId: null, cantidad: 1, precio: 0 }
  mensajeCompra.value = null
  // Listo para buscar el siguiente producto
  nextTick(() => inputBuscarCompra.value?.focus())
}

const totalCarritoCompra = computed(() => redondear2(carritoCompra.value.reduce((acc, i) => acc + i.subtotal, 0)))

// Ventana de confirmación
const mostrarConfirmacion = ref(false)
const errorConfirmacion = ref('')
const botonConfirmarCompra = ref(null)
const nombreProveedorCompra = computed(() => proveedores.value.find(p => p.id === proveedorId.value)?.nombre || 'Sin proveedor especificado')
const itemsConPrecioCero = computed(() => carritoCompra.value.filter(i => i.precio_unitario === 0))

const pedirConfirmacion = () => {
  if (!carritoCompra.value.length || loading.value) return
  errorConfirmacion.value = ''
  mostrarConfirmacion.value = true
  nextTick(() => botonConfirmarCompra.value?.focus())
}
const cancelarConfirmacion = () => { if (!loading.value) mostrarConfirmacion.value = false }
const alTeclear = (e) => { if (e.key === 'Escape' && mostrarConfirmacion.value) cancelarConfirmacion() }

const registrarCompra = async () => {
  if (loading.value || !carritoCompra.value.length) return
  loading.value = true
  errorConfirmacion.value = ''
  try {
    const items = carritoCompra.value.map(i => ({ nivel_id: i.nivelId, cantidad: i.cantidad, precio_unitario: i.precio_unitario, subtotal: i.subtotal }))
    const result = await inventarioService.registrarCompra(items, notasCompra.value, proveedorId.value)
    mostrarConfirmacion.value = false
    mensajeCompra.value = {
      texto: `✅ Compra ${result.numero_compra} registrada por Bs. ${Number(result.total).toFixed(2)}`,
      aviso: result.aviso || null
    }
    carritoCompra.value = []
    notasCompra.value = ''
    proveedorId.value = null
    await cargarDatos()
  } catch (e) {
    errorConfirmacion.value = 'No se pudo registrar la compra: ' + (e.response?.data?.detail || e.message)
  } finally {
    loading.value = false
  }
}
</script>