"""
Promociones y combos.

  Admin (crear, editar, pausar, borrar)   →  /promociones/...
  POS   (ver las vigentes y calcular)     →  /promociones/vigentes  y  /promociones/calcular

Cómo funcionan está explicado en app/promociones_motor.py. Todo esto solo existe en los negocios
que lo tienen prendido (app/negocios.py, "funciones") y en cuya base de datos se ejecutó
sql/promociones.sql.
"""
import math
import re
from datetime import date, datetime, timezone
from typing import List, Literal, Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Request
from pydantic import BaseModel, Field, ValidationError, model_validator

from app import promociones_db as db
from app import promociones_motor as motor
from app.core import historial
from app.core.auth import modulo, usuario_actual
from app.negocios import funcion_activa
from app.supabase_client import supabase

router = APIRouter(prefix="/promociones", tags=["Promociones"])


def requiere_funcion(nombre: str):
    def verificar(usuario: dict = Depends(usuario_actual)) -> dict:
        if not funcion_activa(usuario["negocio"], nombre):
            raise HTTPException(status_code=403, detail="Las promociones no están activas en este negocio")
        return usuario
    return verificar


PARA_ADMIN = [Depends(modulo("promociones")), Depends(requiere_funcion("promociones"))]
PARA_CAJA = [Depends(modulo("ventas")), Depends(requiere_funcion("promociones"))]


# ── Datos que llegan del navegador ────────────────────────────────────
class ItemPromocion(BaseModel):
    nivel_id: int
    cantidad: int = Field(ge=1, le=999)


_HORA = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)(:[0-5]\d)?$")


def _hora(valor, etiqueta):
    if valor in (None, ""):
        return None
    m = _HORA.match(str(valor).strip())
    if not m:
        raise ValueError(f"La {etiqueta} no es válida (usa el formato 18:30)")
    return f"{int(m.group(1)):02d}:{m.group(2)}"


def _numero(valor, etiqueta, minimo=0.0, maximo=1_000_000.0):
    if valor is None:
        return None
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not math.isfinite(valor):
        raise ValueError(f"{etiqueta} no es un número válido")
    if valor < minimo or valor > maximo:
        raise ValueError(f"{etiqueta} no es válido")
    return round(float(valor), 2)


class PromocionIn(BaseModel):
    nombre: str
    descripcion: Optional[str] = None
    tipo: Literal["regalo", "combo", "descuento"]
    activa: bool = True
    lleva: List[ItemPromocion] = Field(default_factory=list)
    regalo: List[ItemPromocion] = Field(default_factory=list)
    precio_combo: Optional[float] = None
    descuento_modo: Optional[Literal["porcentaje", "monto", "gratis"]] = None
    descuento_valor: Optional[float] = None
    fecha_inicio: Optional[date] = None
    fecha_fin: Optional[date] = None
    dias_semana: List[int] = Field(default_factory=list)
    hora_inicio: Optional[str] = None
    hora_fin: Optional[str] = None
    limite_por_venta: Optional[int] = None
    prioridad: int = 0

    @model_validator(mode="after")
    def coherente(self):
        self.nombre = (self.nombre or "").strip()
        if len(self.nombre) < 2:
            raise ValueError("Escribe un nombre para la promoción")
        if len(self.nombre) > 80:
            raise ValueError("El nombre es muy largo (máximo 80 letras)")
        self.descripcion = (self.descripcion or "").strip()[:200] or None

        if not self.lleva:
            raise ValueError("Elige al menos un producto que el cliente lleve")
        if len(self.lleva) > 20 or len(self.regalo) > 20:
            raise ValueError("Demasiados productos en la promoción (máximo 20)")
        for lista, donde in ((self.lleva, "lo que lleva el cliente"), (self.regalo, "los regalos")):
            if len({i.nivel_id for i in lista}) != len(lista):
                raise ValueError(f"Hay un producto repetido en {donde}: súmalo en una sola fila")

        if self.tipo == "regalo":
            if not self.regalo:
                raise ValueError("Elige qué producto se regala")
            self.precio_combo = self.descuento_modo = self.descuento_valor = None
        elif self.tipo == "combo":
            self.regalo = []
            self.descuento_modo = self.descuento_valor = None
            self.precio_combo = _numero(self.precio_combo, "El precio del combo", minimo=0.01)
            if self.precio_combo is None:
                raise ValueError("Pon el precio del combo")
        else:
            self.regalo = []
            self.precio_combo = None
            if not self.descuento_modo or self.descuento_valor is None:
                raise ValueError("Elige el tipo de descuento y su valor")
            valor = _numero(self.descuento_valor, "El descuento", minimo=0.01)
            if self.descuento_modo == "porcentaje" and valor > 100:
                raise ValueError("El porcentaje no puede pasar de 100")
            if self.descuento_modo == "gratis":
                if valor != int(valor):
                    raise ValueError("Las unidades gratis deben ser un número entero")
                if int(valor) >= sum(i.cantidad for i in self.lleva):
                    raise ValueError("Las unidades gratis deben ser menos que las que lleva el cliente (si no, todo sería gratis)")
            self.descuento_valor = valor

        dias = sorted(set(self.dias_semana))
        if any(d < 1 or d > 7 for d in dias):
            raise ValueError("Los días van de 1 (lunes) a 7 (domingo)")
        self.dias_semana = [] if len(dias) == 7 else dias

        if self.fecha_inicio and self.fecha_fin and self.fecha_fin < self.fecha_inicio:
            raise ValueError("La fecha final no puede ser anterior a la inicial")
        self.hora_inicio, self.hora_fin = _hora(self.hora_inicio, "hora de inicio"), _hora(self.hora_fin, "hora final")
        if self.hora_inicio and self.hora_inicio == self.hora_fin:
            raise ValueError("La hora de inicio y la final no pueden ser iguales")

        if self.limite_por_venta is not None and not (1 <= self.limite_por_venta <= 999):
            raise ValueError("El límite por venta debe ser de 1 a 999")
        if not (-100 <= self.prioridad <= 100):
            raise ValueError("La prioridad debe estar entre -100 y 100")
        return self


_CAMPOS = {"nombre": "el nombre", "tipo": "el tipo", "lleva": "lo que lleva el cliente", "regalo": "los regalos",
           "precio_combo": "el precio del combo", "descuento_valor": "el descuento", "fecha_inicio": "la fecha inicial",
           "fecha_fin": "la fecha final", "dias_semana": "los días", "hora_inicio": "la hora de inicio",
           "hora_fin": "la hora final", "limite_por_venta": "el límite por venta", "prioridad": "la prioridad"}


def _validar(cuerpo: dict) -> PromocionIn:
    try:
        return PromocionIn.model_validate(cuerpo)
    except ValidationError as e:
        for err in e.errors():
            if err["type"] == "value_error":
                raise HTTPException(status_code=400, detail=err["msg"].replace("Value error, ", "", 1))
        campo = str(e.errors()[0]["loc"][0]) if e.errors() and e.errors()[0]["loc"] else ""
        raise HTTPException(status_code=400, detail=f"Revisa {_CAMPOS.get(campo, 'los datos')} de la promoción")


def _preparar(p: PromocionIn, usuario: dict) -> tuple:
    """Verifica que los productos existan y arma lo que se guarda: (datos, items, niveles)."""
    ids = [i.nivel_id for i in p.lleva + p.regalo]
    niveles = db.cargar_niveles(ids)
    faltan = [n for n in ids if n not in niveles or not niveles[n]["activo"]]
    if faltan:
        raise HTTPException(status_code=400, detail="Uno de los productos elegidos ya no existe o fue eliminado. Actualiza la pantalla.")
    datos = {
        "nombre": p.nombre, "descripcion": p.descripcion, "tipo": p.tipo, "activa": p.activa,
        "precio_combo": p.precio_combo, "descuento_modo": p.descuento_modo, "descuento_valor": p.descuento_valor,
        "fecha_inicio": p.fecha_inicio.isoformat() if p.fecha_inicio else None,
        "fecha_fin": p.fecha_fin.isoformat() if p.fecha_fin else None,
        "dias_semana": p.dias_semana, "hora_inicio": p.hora_inicio, "hora_fin": p.hora_fin,
        "limite_por_venta": p.limite_por_venta, "prioridad": p.prioridad, "usuario": usuario.get("username"),
    }
    items = ([{"rol": "lleva", "nivel_id": i.nivel_id, "cantidad": i.cantidad} for i in p.lleva]
             + [{"rol": "regalo", "nivel_id": i.nivel_id, "cantidad": i.cantidad} for i in p.regalo])
    return datos, items, niveles


def _regla(datos: dict, items: list, niveles: dict) -> str:
    return motor.texto_regla({**datos, "items": items}, niveles)


# ── Admin ─────────────────────────────────────────────────────────────
@router.get("/", dependencies=PARA_ADMIN)
def listar():
    return db.listar_para_admin()


@router.post("/", dependencies=PARA_ADMIN)
def crear(request: Request, cuerpo: dict = Body(...), usuario: dict = Depends(usuario_actual)):
    p = _validar(cuerpo)
    datos, items, niveles = _preparar(p, usuario)
    nuevo_id = db.guardar(None, datos, items)
    historial.registrar(
        request, "promocion_creada", f"{p.nombre} · {_regla(datos, items, niveles)} · {motor.texto_vigencia(datos)}",
        modulo="promociones", datos={"promocion_id": nuevo_id, "tipo": p.tipo, "activa": p.activa},
    )
    return {"success": True, "id": nuevo_id}


@router.put("/{promocion_id}", dependencies=PARA_ADMIN)
def editar(promocion_id: int, request: Request, cuerpo: dict = Body(...), usuario: dict = Depends(usuario_actual)):
    p = _validar(cuerpo)
    datos, items, niveles = _preparar(p, usuario)
    db.guardar(promocion_id, datos, items)
    historial.registrar(
        request, "promocion_editada", f"{p.nombre} · {_regla(datos, items, niveles)} · {motor.texto_vigencia(datos)}",
        modulo="promociones", datos={"promocion_id": promocion_id, "tipo": p.tipo, "activa": p.activa},
    )
    return {"success": True, "id": promocion_id}


@router.put("/{promocion_id}/activa", dependencies=PARA_ADMIN)
def pausar_o_activar(promocion_id: int, request: Request, cuerpo: dict = Body(...)):
    if not isinstance(cuerpo.get("activa"), bool):
        raise HTTPException(status_code=400, detail="Indica si la promoción debe estar activa o pausada")
    activa = cuerpo["activa"]
    r = supabase.table("promociones")\
        .update({"activa": activa, "actualizado_en": datetime.now(timezone.utc).isoformat()})\
        .eq("id", promocion_id).execute()
    if not r.data:
        raise HTTPException(status_code=404, detail="La promoción ya no existe")
    historial.registrar(
        request, "promocion_activada" if activa else "promocion_pausada",
        f"{r.data[0]['nombre']} · {'activada' if activa else 'pausada'}",
        modulo="promociones", datos={"promocion_id": promocion_id, "activa": activa},
    )
    return {"success": True, "activa": activa}


@router.delete("/{promocion_id}", dependencies=PARA_ADMIN)
def borrar(promocion_id: int, request: Request):
    r = supabase.table("promociones").delete().eq("id", promocion_id).execute()
    if not r.data:
        raise HTTPException(status_code=404, detail="La promoción ya no existe")
    historial.registrar(
        request, "promocion_eliminada", f"{r.data[0]['nombre']} · eliminada (las ventas ya hechas conservan su nombre)",
        modulo="promociones", datos={"promocion_id": promocion_id},
    )
    return {"success": True}


# ── POS ───────────────────────────────────────────────────────────────
class ItemCalculo(BaseModel):
    nivel_id: int
    cantidad: int
    precio_unitario: Optional[float] = None
    precio_manual: bool = False     # true solo si la persona cambió el precio a mano; si no, manda el precio de lista


class CalcularIn(BaseModel):
    items: List[ItemCalculo]
    excluidas: List[int] = Field(default_factory=list)


@router.get("/vigentes", dependencies=PARA_CAJA)
def vigentes():
    return db.vigentes_para_pos()


@router.post("/calcular", dependencies=PARA_CAJA)
def calcular(datos: CalcularIn):
    try:
        lineas = [{"nivel_id": i.nivel_id, "cantidad": i.cantidad,
                   "precio_unitario": i.precio_unitario if i.precio_manual else None} for i in datos.items]
        resultado = db.calcular_carrito(lineas, datos.excluidas)
    except db.ErrorDeCarrito as e:
        raise HTTPException(status_code=e.status, detail=e.mensaje)
    return db.para_respuesta(resultado)
