from fastapi import APIRouter, HTTPException, Depends, Form
from fastapi.security import OAuth2PasswordRequestForm
from app import lotes
from app.negocios import NEGOCIOS, NEGOCIO_POR_DEFECTO, negocio_disponible, motivo_no_disponible, config_publica
from app.supabase_client import db_de
from app.core.security import verify_password, create_access_token

router = APIRouter(prefix="/auth", tags=["Auth"])

@router.post("/login")
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    negocio: str = Form(NEGOCIO_POR_DEFECTO),   # el frontend manda el negocio elegido; sin él, el supermercado
):
    negocio = (negocio or "").strip().lower() or NEGOCIO_POR_DEFECTO
    print(f"👤 Intentando login con: {form_data.username} (negocio: {negocio})")

    if negocio not in NEGOCIOS:
        raise HTTPException(status_code=400, detail="Negocio no válido")
    if not negocio_disponible(negocio):
        print(f"⚠️ {NEGOCIOS[negocio]['nombre']} no disponible: {motivo_no_disponible(negocio)}")
        raise HTTPException(
            status_code=503,
            detail=f"{NEGOCIOS[negocio]['nombre']} todavía no está configurado en el servidor",
        )

    # Usuario y contraseña se buscan SOLO en la base de datos del negocio elegido.
    try:
        result = db_de(negocio).table("usuarios")\
            .select("*")\
            .eq("username", form_data.username)\
            .execute()
    except Exception as e:
        print(f"❌ Error BD: {e}")
        raise HTTPException(status_code=500, detail=f"Error BD: {str(e)}")

    if not result.data:
        print("⚠️ Usuario no encontrado")
        raise HTTPException(status_code=401, detail="Credenciales incorrectas")

    user = result.data[0]
    print(f"✅ Usuario encontrado: {user['username']} / role: {user['role']}")

    if not user.get("hashed_password"):
        raise HTTPException(status_code=500, detail="Usuario sin contraseña configurada")

    if not verify_password(form_data.password, user["hashed_password"]):
        print("❌ Contraseña incorrecta")
        raise HTTPException(status_code=401, detail="Credenciales incorrectas")

    # El negocio va dentro del token (firmado): de ahí en adelante todas las
    # peticiones de esta sesión usan únicamente la base de datos de este negocio.
    token = create_access_token({"sub": user["username"], "role": user["role"], "negocio": negocio})
    print("🎉 Login exitoso")

    return {
        "access_token": token,
        "token_type": "bearer",
        "role": user["role"],
        "username": user["username"],
        # La configuración incluye si ya está instalado el SQL de compras por fecha (el POS le avisa al admin si falta)
        "negocio": lotes.con_estado(config_publica(negocio, user["role"]), negocio),
    }
