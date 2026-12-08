from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Any

DIAS_SEMANA_ES: dict[int, str] = {
    0: "Lunes",
    1: "Martes",
    2: "Miércoles",
    3: "Jueves",
    4: "Viernes",
    5: "Sábado",
    6: "Domingo",
}


def _extraer_fecha_efectiva(orden: dict[str, Any]) -> datetime | None:
    fecha = orden.get("fecha_finalizacion") or orden.get("fecha_creacion")
    if isinstance(fecha, datetime):
        return fecha if fecha.tzinfo else fecha.replace(tzinfo=timezone.utc)
    if isinstance(fecha, str) and fecha.strip():
        try:
            parsed = datetime.fromisoformat(fecha.replace("Z", "+00:00"))
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    return None


def generar_predicciones_demanda(
    ordenes: list[dict[str, Any]],
    dias_horizonte: int = 7,
    categoria: str | None = None,
    categorias_por_producto: dict[int, str] | None = None,
    temperatura_c: float | None = None,
) -> dict[str, Any]:
    """
    Calcula pronóstico de demanda diaria por producto y recomendaciones de
    preparación/abastecimiento a partir del historial de ventas en MongoDB.
    """
    categorias_map = categorias_por_producto or {}
    categoria_filtro = categoria.strip().lower() if categoria and categoria.strip() else None

    # Estructura:
    # ventas_por_dia[producto_id][fecha_dia] -> cantidad vendida ese día
    ventas_por_dia: dict[int, dict[date, float]] = defaultdict(lambda: defaultdict(float))
    nombres_producto: dict[int, str] = {}
    fechas_registradas: set[date] = set()

    for orden in ordenes:
        if orden.get("status") != "finalizado":
            continue

        fecha_dt = _extraer_fecha_efectiva(orden)
        if not fecha_dt:
            continue

        dia_local = fecha_dt.astimezone().date()
        productos = orden.get("productos") or []

        for item in productos:
            raw_pid = item.get("producto_id")
            try:
                pid = int(raw_pid)
            except (TypeError, ValueError):
                continue

            if categoria_filtro:
                cat_prod = categorias_map.get(pid, "").strip().lower()
                if cat_prod != categoria_filtro:
                    continue

            try:
                cantidad = float(item.get("cantidad", 0) or 0)
            except (TypeError, ValueError):
                continue

            if cantidad <= 0:
                continue

            nombre = str(item.get("nombre") or f"Producto {pid}").strip()
            nombres_producto[pid] = nombre
            ventas_por_dia[pid][dia_local] += cantidad
            fechas_registradas.add(dia_local)

    dias_analizados = len(fechas_registradas)
    hoy = datetime.now().astimezone().date()
    predicciones: list[dict[str, Any]] = []
    totales_por_producto: dict[str, float] = defaultdict(float)

    if not ventas_por_dia or dias_analizados == 0:
        recomendaciones = [
            "No hay suficientes ventas finalizadas en el historial para estimar demanda con precisión.",
            "Mantén un stock base conservador y registra cierres de venta diarios para mejorar el pronóstico.",
        ]
        if temperatura_c is not None:
            recomendaciones.append(_recomendacion_clima(temperatura_c))

        return {
            "horizonte_dias": dias_horizonte,
            "categoria": categoria.strip() if categoria and categoria.strip() else None,
            "dias_analizados": 0,
            "predicciones": [],
            "recomendaciones": recomendaciones,
        }

    # Precalcular métricas históricas por producto
    metricas_prod: dict[int, dict[str, Any]] = {}
    for pid, serie_dias in ventas_por_dia.items():
        total_hist = sum(serie_dias.values())
        promedio_diario = total_hist / max(dias_analizados, 1)

        # Promedio por día de la semana (0=Lunes .. 6=Domingo)
        acum_dow: dict[int, list[float]] = defaultdict(list)
        for d, cant in serie_dias.items():
            acum_dow[d.weekday()].append(cant)

        promedio_dow: dict[int, float] = {
            dow: (sum(vals) / len(vals)) for dow, vals in acum_dow.items() if vals
        }

        # Factor de tendencia reciente (últimos 7 días vs anteriores)
        corte_reciente = hoy - timedelta(days=7)
        reciente = sum(c for d, c in serie_dias.items() if d >= corte_reciente)
        anterior = sum(c for d, c in serie_dias.items() if d < corte_reciente)

        if anterior > 0 and reciente > 0:
            ratio = reciente / anterior
            factor_tendencia = max(0.75, min(1.35, ratio))
        else:
            factor_tendencia = 1.0

        if dias_analizados >= 14:
            confianza = "alta"
        elif dias_analizados >= 5:
            confianza = "media"
        else:
            confianza = "baja"

        metricas_prod[pid] = {
            "promedio_diario": promedio_diario,
            "promedio_dow": promedio_dow,
            "factor_tendencia": factor_tendencia,
            "confianza": confianza,
        }

    # Proyectar para los próximos `dias_horizonte` días
    for offset in range(1, dias_horizonte + 1):
        fecha_obj = hoy + timedelta(days=offset)
        dow = fecha_obj.weekday()
        nombre_dia = DIAS_SEMANA_ES[dow]

        for pid, nombre in nombres_producto.items():
            m = metricas_prod[pid]
            base_dia = m["promedio_dow"].get(dow, m["promedio_diario"])
            estimada = round(max(0.0, base_dia * m["factor_tendencia"]), 2)

            predicciones.append(
                {
                    "fecha": fecha_obj,
                    "dia_semana": nombre_dia,
                    "producto_id": pid,
                    "nombre": nombre,
                    "demanda_estimada": estimada,
                    "nivel_confianza": m["confianza"],
                }
            )
            totales_por_producto[nombre] += estimada

    # Ordenar predicciones por fecha y mayor demanda estimada
    predicciones.sort(key=lambda x: (x["fecha"], -x["demanda_estimada"], x["nombre"]))

    recomendaciones = _construir_recomendaciones(
        totales_por_producto=totales_por_producto,
        dias_horizonte=dias_horizonte,
        temperatura_c=temperatura_c,
    )

    return {
        "horizonte_dias": dias_horizonte,
        "categoria": categoria.strip() if categoria and categoria.strip() else None,
        "dias_analizados": dias_analizados,
        "predicciones": predicciones,
        "recomendaciones": recomendaciones,
    }


def _recomendacion_clima(temperatura_c: float) -> str:
    if temperatura_c >= 28:
        return (
            f"Con temperatura de {temperatura_c:.1f} °C, prioriza insumos para platillos fríos "
            "(ceviches, cocteles, tostadas) y bebidas frías."
        )
    if temperatura_c <= 18:
        return (
            f"Con temperatura de {temperatura_c:.1f} °C, refuerza preparaciones calientes "
            "(caldos, cazuelas y sopas) frente a platillos fríos."
        )
    return f"Temperatura moderada de {temperatura_c:.1f} °C: mantén un balance estándar entre platillos fríos y calientes."


def _construir_recomendaciones(
    totales_por_producto: dict[str, float],
    dias_horizonte: int,
    temperatura_c: float | None,
) -> list[str]:
    ranking = sorted(totales_por_producto.items(), key=lambda x: x[1], reverse=True)
    recomendaciones: list[str] = []

    top_alta = [(n, t) for n, t in ranking[:3] if t > 0]
    if top_alta:
        resumen_alta = ", ".join(f"{n} (~{t:.0f} u. en {dias_horizonte}d)" for n, t in top_alta)
        recomendaciones.append(
            f"Alta rotación proyectada: asegúrate de abastecer y preparar con anticipación {resumen_alta}."
        )

    baja_rotacion = [n for n, t in ranking if t <= 1.0]
    if baja_rotacion:
        muestra_baja = ", ".join(baja_rotacion[:3])
        recomendaciones.append(
            f"Baja rotación estimada en {muestra_baja}: evita compras excesivas para reducir merma en insumos frescos."
        )

    if not recomendaciones:
        recomendaciones.append(
            "La demanda proyectada es baja o uniforme; ajusta compras de acuerdo con el stock mínimo actual."
        )

    if temperatura_c is not None:
        recomendaciones.append(_recomendacion_clima(temperatura_c))

    return recomendaciones