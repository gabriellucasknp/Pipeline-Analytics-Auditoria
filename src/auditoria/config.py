"""Configurações de conexão, diretórios e parâmetros Spark do pipeline."""
import os
from pathlib import Path
from urllib.parse import unquote, urlparse

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def get_dw_dsn() -> str:
    return os.environ.get("DW_DSN", "postgresql://airflow:airflow@postgres:5432/dw")


def get_data_dir() -> Path:
    return Path(os.environ.get("DATA_DIR", str(PROJECT_ROOT / "data")))


def get_spark_jars() -> str:
    return os.environ.get("SPARK_JARS", "/opt/spark-jars/postgresql-42.7.4.jar")


def jdbc_url(dsn: str | None = None) -> tuple[str, dict[str, str]]:
    """Converte um DSN libpq em (jdbc_url, propriedades_jdbc)."""
    parsed = urlparse(dsn or get_dw_dsn())
    host = parsed.hostname or "postgres"
    port = parsed.port or 5432
    db = parsed.path.lstrip("/")
    url = f"jdbc:postgresql://{host}:{port}/{db}"
    props = {
        "user": unquote(parsed.username or "airflow"),
        "password": unquote(parsed.password or "airflow"),
        "driver": "org.postgresql.Driver",
    }
    return url, props
