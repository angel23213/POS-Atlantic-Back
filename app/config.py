import os
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from dotenv import load_dotenv

load_dotenv()


def build_database_url() -> str:
    raw_url = os.getenv("DATABASE_URL", "").strip()
    if not raw_url:
        raise RuntimeError("Falta configurar la variable de entorno DATABASE_URL.")

    # Quita comillas accidentales si vienen desde variables de entorno o .env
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


settings = Settings()