from fastapi import FastAPI, HTTPException, Query, status
from app.config import settings
from app.db import get_db_connection, get_mongo_orders_collection
from app.predictor import generar_predicciones_demanda
from app.schemas import (
    AjusteInventarioRequest,
    AjusteInventarioResponse,
    CategoriaOut,
    PrediccionDemandaResponse,
    PresentacionOut,
    ProductoOut,
    SolicitudPrediccion,
)
app = FastAPI(title=settings.APP_NAME, version=settings.APP_VERSION)


def _validar_rol_escritura(rol: str) -> None:
    if rol not in ("administrador", "vendedor"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"El rol '{rol}' no tiene permisos para modificar el inventario.",
        )


def _validar_rol_administrador(rol: str) -> None:
    if rol != "administrador":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo el rol 'administrador' tiene acceso al agente predictivo de demanda.",
        )

@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": settings.APP_NAME}


@app.get("/categorias", response_model=list[CategoriaOut])
def listar_categorias() -> list[dict]:
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, nombre, descripcion
                FROM categorias_producto
                ORDER BY nombre ASC
                """
            )
            return cur.fetchall()


@app.get("/productos", response_model=list[ProductoOut])
def listar_productos(
    categoria_id: int | None = Query(default=None, gt=0),
    buscar: str | None = Query(default=None, min_length=1, max_length=140),
    solo_activos: bool = Query(default=True),
) -> list[ProductoOut]:
    filtros: list[str] = []
    params: list[object] = []

    if solo_activos:
        filtros.append("p.activo = TRUE")
    if categoria_id is not None:
        filtros.append("p.categoria_id = %s")
        params.append(categoria_id)
    if buscar:
        filtros.append("p.nombre ILIKE %s")
        params.append(f"%{buscar.strip()}%")

    where_clause = f"WHERE {' AND '.join(filtros)}" if filtros else ""

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT
                    p.id,
                    p.categoria_id,
                    c.nombre AS categoria_nombre,
                    p.nombre,
                    p.descripcion,
                    p.costo_elaboracion,
                    p.precio,
                    p.inventario,
                    p.imagen,
                    p.activo,
                    p.fecha_registro
                FROM productos p
                JOIN categorias_producto c ON c.id = p.categoria_id
                {where_clause}
                ORDER BY p.id ASC
                """,
                params,
            )
            productos_rows = cur.fetchall()
            if not productos_rows:
                return []

            producto_ids = [row["id"] for row in productos_rows]
            cur.execute(
                """
                SELECT id, producto_id, etiqueta_tamanio, incremento_precio, activo
                FROM presentaciones_producto
                WHERE producto_id = ANY(%s)
                ORDER BY id ASC
                """,
                (producto_ids,),
            )
            presentaciones_rows = cur.fetchall()

    presentaciones_por_producto: dict[int, list[PresentacionOut]] = {
        pid: [] for pid in producto_ids
    }
    for pres in presentaciones_rows:
        presentaciones_por_producto[pres["producto_id"]].append(PresentacionOut(**pres))

    return [
        ProductoOut(
            **row,
            presentaciones=presentaciones_por_producto.get(row["id"], []),
        )
        for row in productos_rows
    ]


@app.post("/inventario/descontar", response_model=AjusteInventarioResponse)
def descontar_inventario(payload: AjusteInventarioRequest) -> AjusteInventarioResponse:
    _validar_rol_escritura(payload.rol)

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, nombre, inventario, activo
                FROM productos
                WHERE id = %s
                """,
                (payload.producto_id,),
            )
            producto = cur.fetchone()
            if not producto:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Producto no encontrado.",
                )
            if not producto["activo"]:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="El producto está inactivo.",
                )

            inventario_anterior = producto["inventario"]

            # Actualización atómica condicionado a stock suficiente
            cur.execute(
                """
                UPDATE productos
                SET inventario = inventario - %s
                WHERE id = %s
                  AND activo = TRUE
                  AND inventario >= %s
                RETURNING id, nombre, inventario
                """,
                (payload.cantidad, payload.producto_id, payload.cantidad),
            )
            actualizado = cur.fetchone()
            if not actualizado:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        f"Inventario insuficiente para '{producto['nombre']}'. "
                        f"Disponible: {inventario_anterior}, solicitado: {payload.cantidad}."
                    ),
                )

            return AjusteInventarioResponse(
                producto_id=actualizado["id"],
                nombre=actualizado["nombre"],
                operacion="descuento",
                cantidad_aplicada=payload.cantidad,
                inventario_anterior=inventario_anterior,
                inventario_actual=actualizado["inventario"],
                referencia_operacion=payload.referencia_operacion,
            )


@app.post("/inventario/revertir", response_model=AjusteInventarioResponse)
def revertir_inventario(payload: AjusteInventarioRequest) -> AjusteInventarioResponse:
    _validar_rol_escritura(payload.rol)

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, nombre, inventario
                FROM productos
                WHERE id = %s
                """,
                (payload.producto_id,),
            )
            producto = cur.fetchone()
            if not producto:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Producto no encontrado.",
                )

            inventario_anterior = producto["inventario"]

            cur.execute(
                """
                UPDATE productos
                SET inventario = inventario + %s
                WHERE id = %s
                RETURNING id, nombre, inventario
                """,
                (payload.cantidad, payload.producto_id),
            )
            actualizado = cur.fetchone()

            return AjusteInventarioResponse(
                producto_id=actualizado["id"],
                nombre=actualizado["nombre"],
                operacion="reversion",
                cantidad_aplicada=payload.cantidad,
                inventario_anterior=inventario_anterior,
                inventario_actual=actualizado["inventario"],
                referencia_operacion=payload.referencia_operacion,
            )

@app.post("/api/predicciones/demanda", response_model=PrediccionDemandaResponse)
def predecir_demanda(payload: SolicitudPrediccion) -> PrediccionDemandaResponse:
    _validar_rol_administrador(payload.rol)

    col_orders = get_mongo_orders_collection()
    if col_orders is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MongoDB Atlas no está configurado en el servicio de analítica.",
        )

    ordenes = list(col_orders.find({"status": "finalizado"}))

    categorias_por_producto: dict[int, str] = {}
    if payload.categoria:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT p.id, c.nombre AS categoria_nombre
                    FROM productos p
                    JOIN categorias_producto c ON c.id = p.categoria_id
                    """
                )
                for fila in cur.fetchall():
                    categorias_por_producto[int(fila["id"])] = str(fila["categoria_nombre"])

    resultado = generar_predicciones_demanda(
        ordenes=ordenes,
        dias_horizonte=payload.dias_horizonte,
        categoria=payload.categoria,
        categorias_por_producto=categorias_por_producto,
        temperatura_c=payload.temperatura_c,
    )
    return PrediccionDemandaResponse(**resultado)