import psycopg2.extras
import psycopg2
import os
from dotenv import load_dotenv

load_dotenv()


def _parse_port(value, default=5432):
    if value is None or str(value).strip() == "":
        return default
    try:
        return int(value)
    except ValueError:
        return default


conn_params = {
    "dbname": os.getenv("DB_NAME"),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
    "host": os.getenv("DB_HOST", "localhost"),
    "port": _parse_port(os.getenv("DB_PORT"), default=5432),
}


def execute_query(query, params=None, number_result=None):
    result = []
    try:
        with psycopg2.connect(**conn_params) as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(query, params)
                if cur.description:
                    if number_result is None:
                        result = cur.fetchall()
                    elif number_result == 1:
                        result = cur.fetchone()
                    else:
                        result = cur.fetchmany(number_result)
    except Exception as e:
        print(f"❌ Erreur SQL : {e}")
        raise RuntimeError(f"Database query failed: {e}") from e

    return result
