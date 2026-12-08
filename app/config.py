import os
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from dotenv import load_dotenv

load_dotenv()


def build_database_url() -> str:
    raw_url = os.getenv("DATABASE_URL", "").strip()
    if not raw_url:
        raise RuntimeError("Falta configurar la variable de entorno DATABASE_URL.")

    if (raw_url.startswith('"') and raw_url.endswith('"')) or (
        raw_url.startswith("'") and raw_url.endswith("'")
    ):
        raw_url = raw_url[1:-1].strip()

    parts = urlsplit(raw_url)
    query_params = dict(parse_qsl(parts.query, keep_blank_values=True))
    query_params.setdefault("sslmode", "require")

    new_query = urlencode(query_params)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, new_query, parts.fragment))


class Settings:
    APP_NAME: str = "Marisqueria Atlantic - Catalogo e Inventario API"
    APP_VERSION: str = "0.1.0"
    DATABASE_URL: str = build_database_url()
    PORT: int = int(os.getenv("PORT", "8000"))
    MONGO_URI: str = (
        os.getenv("MONGO_URI") or os.getenv("MONGODB_URI") or ""
    ).strip()
    MONGODB_DB_NAME: str = os.getenv("MONGODB_DB_NAME", "Atlantic").strip()
    MONGODB_ORDERS_COLLECTION: str = os.getenv(
        "MONGODB_ORDERS_COLLECTION", "orders"
    ).strip()


settings = Settings()