from contextlib import contextmanager
from typing import Iterator
import psycopg
from psycopg.rows import dict_row
from app.config import settings
from pymongo import MongoClient
from pymongo.errors import PyMongoError


@contextmanager
def get_db_connection(connect_timeout: int = 10) -> Iterator[psycopg.Connection]:
    try:
        conn = psycopg.connect(
            settings.DATABASE_URL,
            connect_timeout=connect_timeout,
            row_factory=dict_row,
        )
    except psycopg.OperationalError as exc:
        raise RuntimeError(f"Error de conexión a PostgreSQL/Supabase: {exc}") from exc

    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_mongo_orders_collection():
    if not settings.MONGO_URI:
        return None
    try:
        client = MongoClient(settings.MONGO_URI, serverSelectionTimeoutMS=5000)
        db = client[settings.MONGODB_DB_NAME]
        return db[settings.MONGODB_ORDERS_COLLECTION]
    except PyMongoError as exc:
        raise RuntimeError(f"Error de conexión a MongoDB Atlas: {exc}") from exc