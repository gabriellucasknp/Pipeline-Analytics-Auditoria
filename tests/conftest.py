import os
from urllib.parse import urlparse

import pytest


def _configurar_dsn_teste() -> str:
    dsn_atual = os.environ.get("DW_DSN", "postgresql://airflow:airflow@postgres:5432/dw_test")
    parsed = urlparse(dsn_atual)
    db_name = parsed.path.lstrip("/")
    if not db_name.endswith("_test"):
        dsn_atual = parsed._replace(path="/dw_test").geturl()
    db_final = urlparse(dsn_atual).path.lstrip("/")
    if not db_final.endswith("_test"):
        raise RuntimeError(f"Banco de teste inválido (precisa terminar com _test): {db_final}")
    os.environ["DW_DSN"] = dsn_atual
    return dsn_atual


TEST_DSN = _configurar_dsn_teste()


@pytest.fixture
def banco_limpo():
    pytest.importorskip("psycopg2")
    from auditoria.db import aplicar_ddl, conectar

    dsn = _configurar_dsn_teste()
    assert urlparse(dsn).path.lstrip("/").endswith("_test")
    with conectar(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute("DROP SCHEMA IF EXISTS staging, dw, mart CASCADE;")
    aplicar_ddl(dsn)
    return dsn
