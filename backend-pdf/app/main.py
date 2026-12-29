from fastapi import FastAPI, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import os
from app.routers import auth, negocio, inventario, ventas, categoria, reportes, caja, dashboard, proveedores, pedidos, pedidos_vendedores, clientes, historial, promociones
from app.core.auth import modulo, NegocioMiddleware, CABECERA_TOKEN_NUEVO
from app.negocios import NEGOCIOS, NegocioNoConfigurado, motivo_no_disponible
app = FastAPI()

origins = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",") if o.strip()]

# Al arrancar queda anotado en el registro qué negocios están listos (solo nombres, nunca llaves).
for _id, _datos in NEGOCIOS.items():
    _motivo = motivo_no_disponible(_id)
    print(f"{'✅' if _motivo is None else '⚠️'} {_datos['nombre']}: "
          + ("base de datos configurada" if _motivo is None else f"NO disponible ({_motivo})"))


# Si la sesión se renovó durante esta petición (ver app/core/auth.py),
# se manda el token nuevo al navegador en una cabecera.
@app.middleware("http")
async def entregar_token_renovado(request: Request, call_next):
    response = await call_next(request)
    token_nuevo = getattr(request.state, "token_renovado", None)
    if token_nuevo:
        response.headers[CABECERA_TOKEN_NUEVO] = token_nuevo
    return response


# Anota el negocio de la sesión (viene dentro del token) para que cada petición use
# únicamente la base de datos de su negocio. Ver app/negocios.py.
app.add_middleware(NegocioMiddleware)


app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=[CABECERA_TOKEN_NUEVO],  # sin esto el navegador no deja leer el token renovado
)


# Endpoint liviano para el ping de mantenimiento (UptimeRobot / cron-job.org),
# NO toca Supabase para nada — solo mantiene despierto el contenedor de Render.
# Acepta HEAD porque UptimeRobot revisa así; sin esto respondía 405.
@app.api_route("/health", methods=["GET", "HEAD"])
def health_check():
    return {"status": "ok"}


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    origin = request.headers.get("origin")
    headers = {}
    if origin and origin in origins:
        headers["Access-Control-Allow-Origin"] = origin
        headers["Access-Control-Allow-Credentials"] = "true"
    return JSONResponse(
        status_code=503 if isinstance(exc, NegocioNoConfigurado) else 500,
        content={"detail": str(exc)},
        headers=headers
    )


# ── Quién puede usar cada módulo ──────────────────────────────────────
# Todo exige sesión iniciada, salvo /auth/login, /negocio/lista y /health.
# Qué roles entran a cada módulo depende del negocio de la sesión: se define en
# app/negocios.py (clave "api"), no aquí.
# Dentro de algunos módulos hay acciones con una regla más estricta
# (ej. en Inventario el vendedor solo puede ver productos, no modificarlos).
def acceso(nombre_modulo):
    return [Depends(modulo(nombre_modulo))]


app.include_router(auth.router)                                         # público: login
app.include_router(negocio.router)                                      # /lista pública; /config exige sesión
app.include_router(dashboard.router, dependencies=acceso("dashboard"))
app.include_router(caja.router, dependencies=acceso("caja"))
app.include_router(ventas.router, dependencies=acceso("ventas"))
app.include_router(reportes.router, dependencies=acceso("reportes"))
app.include_router(proveedores.router, dependencies=acceso("proveedores"))
app.include_router(categoria.router, dependencies=acceso("categorias"))
app.include_router(inventario.router, dependencies=acceso("inventario"))   # escrituras: solo admin/cajero
app.include_router(clientes.router, dependencies=acceso("clientes"))       # borrar: solo admin/cajero
app.include_router(pedidos.router, dependencies=acceso("pedidos"))
app.include_router(pedidos_vendedores.router, dependencies=acceso("pedidos_vendedores"))   # la caja MIRA los pedidos de los vendedores (solo lectura)
app.include_router(historial.router, dependencies=acceso("historial"))
# Promociones: cada ruta declara sus propios permisos (el admin las administra; la caja solo las ve y las calcula)
app.include_router(promociones.router)
