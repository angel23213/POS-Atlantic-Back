from datetime import datetime
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, Field
from datetime import date
from typing import Optional

RolUsuario = Literal["administrador", "vendedor", "consultor"]


class PresentacionOut(BaseModel):
    id: int
    producto_id: int
    etiqueta_tamanio: str
    incremento_precio: Decimal
    activo: bool


class CategoriaOut(BaseModel):
    id: int
    nombre: str
    descripcion: str | None = None


class ProductoOut(BaseModel):
    id: int
    categoria_id: int
    categoria_nombre: str | None = None
    nombre: str
    descripcion: str | None = None
    costo_elaboracion: Decimal
    precio: Decimal
    inventario: int
    imagen: str | None = None
    activo: bool
    fecha_registro: datetime
    presentaciones: list[PresentacionOut] = []


class AjusteInventarioRequest(BaseModel):
    producto_id: int = Field(..., gt=0)
    cantidad: int = Field(..., gt=0, description="Unidades a descontar o revertir")
    rol: RolUsuario = Field(..., description="Rol que solicita la operación")
    referencia_operacion: str | None = Field(
        default=None,
        max_length=100,
        description="Folio de venta o cancelación para trazabilidad",
    )


class AjusteInventarioResponse(BaseModel):
    producto_id: int
    nombre: str
    operacion: Literal["descuento", "reversion"]
    cantidad_aplicada: int
    inventario_anterior: int
    inventario_actual: int
    referencia_operacion: str | None = None

class SolicitudPrediccion(BaseModel):
    dias_horizonte: int = Field(default=7, ge=1, le=31)
    categoria: Optional[str] = Field(default=None, max_length=100)
    rol: RolUsuario = Field(
        default="administrador",
        description="Solo el rol administrador tiene acceso al agente predictivo",
    )
    temperatura_c: Optional[float] = Field(
        default=None,
        description="Temperatura opcional del día para contextualizar recomendaciones",
    )


class PrediccionItem(BaseModel):
  fecha: date
  dia_semana: str
  producto_id: int
  nombre: str
  demanda_estimada: float
  nivel_confianza: Literal["baja", "media", "alta"]


class PrediccionDemandaResponse(BaseModel):
  horizonte_dias: int
  categoria: Optional[str] = None
  dias_analizados: int
  predicciones: list[PrediccionItem]
  recomendaciones: list[str]