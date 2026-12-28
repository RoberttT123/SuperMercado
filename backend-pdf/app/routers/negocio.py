from fastapi import APIRouter, Depends
from app import lotes
from app.core.auth import usuario_actual
from app.negocios import lista_publica, config_publica

router = APIRouter(prefix="/negocio", tags=["Negocio"])


@router.get("/lista")
def lista():
    """Público: los negocios para elegir en la pantalla de inicio de sesión."""
    return lista_publica()


@router.get("/config")
def config(usuario: dict = Depends(usuario_actual)):
    """Datos del negocio de la sesión y las pantallas que le tocan al rol."""
    # Si el negocio usa compras por fecha, se avisa si ya está instalado su SQL (el POS le avisa al admin si falta)
    return lotes.con_estado(config_publica(usuario["negocio"], usuario["role"]), usuario["negocio"])
