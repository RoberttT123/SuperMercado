// ¿Hay alguien usando el sistema? (mueve el mouse, toca la pantalla, escribe o vuelve a esta pestaña)
//
// Sirve para que los avisos automáticos (el numerito de «Pedidos», la lista que se refresca sola)
// no mantengan viva una sesión que quedó abandonada: el servidor renueva la sesión con cada
// petición, así que si una pestaña olvidada preguntara cada minuto, la sesión no vencería nunca.
// Sin actividad por un rato, los avisos se pausan y la sesión vence como siempre (12 horas).
let ultima = Date.now()
let instalado = false

export const anotarActividad = () => {
  ultima = Date.now()
}

// Se puede llamar muchas veces: solo se instala una vez
export function vigilarActividad() {
  if (instalado || typeof window === 'undefined') return
  instalado = true
  anotarActividad() // quien acaba de entrar (o recargó la página) está usando el sistema
  for (const evento of ['pointerdown', 'pointermove', 'keydown', 'wheel', 'touchstart']) {
    window.addEventListener(evento, anotarActividad, { passive: true })
  }
  // Volver a la pestaña (o desbloquear la pantalla) es que alguien llegó: se actualiza al instante
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) anotarActividad()
  })
}

export const hayActividadReciente = (minutos = 30) => Date.now() - ultima <= minutos * 60_000
