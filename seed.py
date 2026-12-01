import os
import random
from decimal import Decimal, ROUND_HALF_UP
from dotenv import load_dotenv
import psycopg

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError("Falta DATABASE_URL en las variables de entorno o .env")


def q2(val: float | Decimal) -> Decimal:
    return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


# Carta base extraída de las imágenes de Marisquería Atlantic
# Formato de categoría: (nombre_categoria, descripcion)
CATEGORIAS = [
    ("Refrescos", "Refrescos y bebidas embotelladas sin alcohol"),
    ("Cervezas", "Cervezas de botella / lata"),
    ("Escarchadas", "Cervezas escarchadas con sal y limón/chile"),
    ("Micheladas", "Micheladas preparadas en presentación Chica o Grande"),
    ("Cervezas Preparadas", "Cervezas preparadas con camarón, ostión o pulpo"),
    ("Cocteles", "Cocteles de mariscos en presentación Chica, Mediana o Grande"),
    ("Caldos y Sopas", "Caldos, sopas y cazuelas calientes de mariscos"),
    ("Especialidades", "Especialidades de la casa y platillos al momento"),
    ("Camarones", "Platillos preparados con camarón"),
    ("Pulpo", "Platillos preparados con pulpo"),
    ("Variedad", "Botanas, órdenes, tostadas, empanadas y tacos"),
    ("Refrescos Preparados", "Bebidas preparadas de la barra"),
]

CERVEZAS_BASE = [
    ("Indio", 35.0, 37.0, (50.0, 100.0), (60.0, 120.0)),
    ("Tecate", 35.0, 37.0, (50.0, 100.0), (60.0, 120.0)),
    ("Sol", 35.0, 37.0, (50.0, 100.0), (60.0, 120.0)),
    ("Dos XX", 37.0, 39.0, (55.0, 110.0), (65.0, 130.0)),
    ("Bohemia", 37.0, 39.0, (55.0, 110.0), (65.0, 130.0)),
    ("Negra Modelo", 37.0, 39.0, (55.0, 110.0), (65.0, 130.0)),
]

COCTELES_BASE = [
    "Camarón",
    "Pulpo",
    "Surimi",
    "Jaiba",
    "Ostión",
    "Campechana",
    "Vuelve a la Vida",
]

# (nombre, precio, costo_aprox, categoria, presentaciones_opcionales)
PRODUCTOS_CARTA = [
    # Refrescos
    ("Boing", 25.0, 11.0, "Refrescos", []),
    ("Jarritos Sabores", 22.0, 10.0, "Refrescos", []),
    ("Coca Cola", 25.0, 12.0, "Refrescos", []),
    ("Zuba y Aga", 22.0, 9.5, "Refrescos", []),
    ("Sangría", 25.0, 11.0, "Refrescos", []),
    ("Agua Mineral", 22.0, 9.0, "Refrescos", []),
    # Refrescos Preparados
    ("Sangría Preparada", 35.0, 14.0, "Refrescos Preparados", []),
    ("Limonada", 35.0, 12.0, "Refrescos Preparados", []),
    ("Toronja", 35.0, 13.0, "Refrescos Preparados", []),
    ("Agua Mineral Preparada", 30.0, 11.0, "Refrescos Preparados", []),
    # Caldos y Sopas
    ("Caldo de Camarón", 110.0, 48.0, "Caldos y Sopas", []),
    ("Caldo de Pescado", 110.0, 45.0, "Caldos y Sopas", []),
    ("Caldo de Camarón Pelado", 120.0, 54.0, "Caldos y Sopas", []),
    ("Sopa de Mariscos", 130.0, 60.0, "Caldos y Sopas", []),
    ("Cazuela de Mariscos", 130.0, 62.0, "Caldos y Sopas", []),
    # Filetes
    ("Filete Empanizado", 140.0, 62.0, "Especialidades", []),
    ("Filete al Mojo de Ajo", 140.0, 60.0, "Especialidades", []),
    ("Filete a la Diabla", 140.0, 60.0, "Especialidades", []),
    ("Filete al Chiltepín", 140.0, 62.0, "Especialidades", []),
    ("Filete Enchipotlado", 140.0, 61.0, "Especialidades", []),
    ("Filete a la Plancha", 140.0, 58.0, "Especialidades", []),
    # Especialidades y Mojarras
    ("Filete Relleno de Quesos", 165.0, 75.0, "Especialidades", []),
    ("Filete Relleno Mariscos", 190.0, 88.0, "Especialidades", []),
    ("Parrillada", 175.0, 82.0, "Especialidades", []),
    ("Parrillada con Queso", 185.0, 86.0, "Especialidades", []),
    (
        "Mojarra Empapelada (20 min)",
        170.0,
        78.0,
        "Especialidades",
        [("Mediana", 0.0), ("Grande", 35.0)],
    ),
    (
        "Mojarra al Mojo de Ajo (20 min)",
        155.0,
        70.0,
        "Especialidades",
        [("Mediana", 0.0), ("Grande", 35.0)],
    ),
    (
        "Mojarra a la Diabla (20 min)",
        155.0,
        70.0,
        "Especialidades",
        [("Mediana", 0.0), ("Grande", 35.0)],
    ),
    (
        "Mojarra al Chiltepín (20 min)",
        160.0,
        72.0,
        "Especialidades",
        [("Mediana", 0.0), ("Grande", 35.0)],
    ),
    (
        "Mojarra Enchipotlada (20 min)",
        160.0,
        72.0,
        "Especialidades",
        [("Mediana", 0.0), ("Grande", 35.0)],
    ),
    # Camarones
    ("Camarones Empanizados", 190.0, 86.0, "Camarones", []),
    ("Camarones al Mojo de Ajo", 190.0, 84.0, "Camarones", []),
    ("Camarones a la Diabla", 190.0, 84.0, "Camarones", []),
    ("Camarones Enchipotlados", 190.0, 85.0, "Camarones", []),
    ("Camarones al Chiltepín", 190.0, 86.0, "Camarones", []),
    ("Camarones para Pelar", 160.0, 74.0, "Camarones", []),
    # Pulpo
    ("Pulpo al Mojo de Ajo", 165.0, 74.0, "Pulpo", []),
    ("Pulpo a la Diabla", 165.0, 74.0, "Pulpo", []),
    ("Pulpo al Chiltepín", 165.0, 76.0, "Pulpo", []),
    ("Pulpo Enchipotlado", 165.0, 75.0, "Pulpo", []),
    # Variedad
    ("Pescadito Capeado (Orden 3)", 90.0, 38.0, "Variedad", []),
    ("Pescadillas (Orden 3)", 50.0, 21.0, "Variedad", []),
    ("Tostadas de Mariscos (Orden 3)", 110.0, 48.0, "Variedad", []),
    ("Tostadas de Camarón", 120.0, 52.0, "Variedad", []),
    ("Empanadas de Camarón", 38.0, 16.0, "Variedad", []),
    ("Tacos de Camarón (Orden 3)", 95.0, 42.0, "Variedad", []),
]

for cer, p_cer, p_esc, (m_chi, m_gde), (prep_chi, prep_gde) in CERVEZAS_BASE:
    PRODUCTOS_CARTA.append((cer, p_cer, round(p_cer * 0.48, 2), "Cervezas", []))
    PRODUCTOS_CARTA.append(
        (f"Escarchada {cer}", p_esc, round(p_esc * 0.48, 2), "Escarchadas", [])
    )
    PRODUCTOS_CARTA.append(
        (
            f"Michelada {cer}",
            m_chi,
            round(m_chi * 0.45, 2),
            "Micheladas",
            [("Chica", 0.0), ("Grande", round(m_gde - m_chi, 2))],
        )
    )
    for topping in ("Camarón", "Ostión", "Pulpo"):
        PRODUCTOS_CARTA.append(
            (
                f"Cerveza Preparada {cer} ({topping})",
                prep_chi,
                round(prep_chi * 0.50, 2),
                "Cervezas Preparadas",
                [("Chica", 0.0), ("Grande", round(prep_gde - prep_chi, 2))],
            )
        )

for coctel in COCTELES_BASE:
    PRODUCTOS_CARTA.append(
        (
            f"Cóctel de {coctel}",
            90.0,
            40.0,
            "Cocteles",
            [("Chica", 0.0), ("Mediana", 25.0), ("Grande", 45.0)],
        )
    )

# Generación de productos adicionales hasta superar holgadamente los 200 registros
EXTRA_GENERADORES = [
    ("Camarones", "estilo Costa", 195.0, 88.0),
    ("Camarones", "al Ajillo", 190.0, 84.0),
    ("Camarones", "a la Mantequilla", 185.0, 82.0),
    ("Camarones", "Gratinados", 205.0, 94.0),
    ("Camarones", "al Coco", 195.0, 87.0),
    ("Pulpo", "a la Plancha", 165.0, 73.0),
    ("Pulpo", "al Ajillo", 165.0, 74.0),
    ("Pulpo", "a la Gallega", 175.0, 80.0),
    ("Especialidades", "Charola de Mariscos Familiar", 380.0, 185.0),
    ("Especialidades", "Botana Atlantic Especial", 240.0, 110.0),
    ("Variedad", "Tostada de Ceviche de Pescado", 42.0, 17.0),
    ("Variedad", "Tostada de Pulpo", 55.0, 24.0),
    ("Variedad", "Tostada de Jaiba", 48.0, 20.0),
    ("Variedad", "Empanada de Queso y Camarón", 42.0, 18.0),
    ("Variedad", "Orden Extra de Aguacate", 28.0, 12.0),
    ("Variedad", "Orden de Salsa Habanero / Chiltepín", 15.0, 4.0),
    ("Caldos y Sopas", "Caldo de Jaiba", 125.0, 56.0),
    ("Caldos y Sopas", "Sopa de Camarón con Verduras", 120.0, 52.0),
    ("Refrescos Preparados", "Naranjada Natural", 35.0, 13.0),
    ("Refrescos Preparados", "Clamato Preparado", 45.0, 18.0),
]

rng = random.Random(20261110)

todos_productos = list(PRODUCTOS_CARTA)
contador_extra = 1
while len(todos_productos) < 210:
    cat, base_nombre, precio_base, costo_base = EXTRA_GENERADORES[
        (contador_extra - 1) % len(EXTRA_GENERADORES)
    ]
    variacion = rng.choice(["Clásico", "Picante", "Suave", "Especial", "Con Limón", "Extra"])
    nombre_unico = f"{base_nombre} - {variacion} #{contador_extra}"
    delta = rng.choice([-10.0, 0.0, 5.0, 10.0, 15.0])
    precio_final = max(20.0, precio_base + delta)
    costo_final = max(5.0, min(precio_final * 0.65, costo_base + delta * 0.45))
    todos_productos.append((nombre_unico, precio_final, costo_final, cat, []))
    contador_extra += 1


def seed() -> None:
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            categoria_ids: dict[str, int] = {}

            for nombre_cat, desc_cat in CATEGORIAS:
                cur.execute(
                    """
                    INSERT INTO categorias_producto (nombre, descripcion)
                    VALUES (%s, %s)
                    ON CONFLICT (nombre) DO UPDATE
                        SET descripcion = EXCLUDED.descripcion
                    RETURNING id
                    """,
                    (nombre_cat, desc_cat),
                )
                categoria_ids[nombre_cat] = cur.fetchone()[0]

            productos_insertados = 0
            for nombre, precio, costo, cat_nombre, presentaciones in todos_productos:
                cat_id = categoria_ids[cat_nombre]
                stock_inicial = rng.randint(15, 120)
                descripcion = f"{nombre} — Categoría {cat_nombre} (Marisquería Atlantic)"

                cur.execute(
                    """
                    INSERT INTO productos (
                        categoria_id, nombre, descripcion,
                        costo_elaboracion, precio, inventario, activo
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, TRUE)
                    ON CONFLICT (nombre, categoria_id) DO UPDATE
                        SET descripcion = EXCLUDED.descripcion,
                            costo_elaboracion = EXCLUDED.costo_elaboracion,
                            precio = EXCLUDED.precio,
                            activo = TRUE
                    RETURNING id
                    """,
                    (
                        cat_id,
                        nombre,
                        descripcion,
                        q2(costo),
                        q2(precio),
                        stock_inicial,
                    ),
                )
                producto_id = cur.fetchone()[0]
                productos_insertados += 1

                for etiqueta, incremento in presentaciones:
                    cur.execute(
                        """
                        INSERT INTO presentaciones_producto (
                            producto_id, etiqueta_tamanio, incremento_precio, activo
                        )
                        VALUES (%s, %s, %s, TRUE)
                        ON CONFLICT (producto_id, etiqueta_tamanio) DO UPDATE
                            SET incremento_precio = EXCLUDED.incremento_precio,
                                activo = TRUE
                        """,
                        (producto_id, etiqueta, q2(incremento)),
                    )

            cur.execute("SELECT COUNT(*) FROM productos;")
            total_en_bd = cur.fetchone()[0]

        conn.commit()
        print(f"Listo. Productos procesados: {productos_insertados} | Total en BD: {total_en_bd}")


if __name__ == "__main__":
    seed()  