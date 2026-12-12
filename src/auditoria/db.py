"""Helpers de acesso ao PostgreSQL e aplicação de DDL."""
from contextlib import contextmanager
from pathlib import Path

import psycopg2

from auditoria.config import PROJECT_ROOT, get_dw_dsn


@contextmanager
def conectar(dsn: str | None = None):
    conn = psycopg2.connect(dsn or get_dw_dsn())
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def executar_arquivo(path: Path, dsn: str | None = None) -> None:
    sql = Path(path).read_text(encoding="utf-8").strip()
    if not sql:
        return
    with conectar(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)


def aplicar_ddl(dsn: str | None = None) -> None:
    ddl_dir = PROJECT_ROOT / "sql" / "ddl"
    for arquivo in sorted(ddl_dir.glob("*.sql")):
        executar_arquivo(arquivo, dsn=dsn)
