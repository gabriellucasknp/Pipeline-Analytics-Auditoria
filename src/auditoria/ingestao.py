"""Ingestão idempotente das fontes ERP (CSV) e API (JSON) para staging."""
import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from psycopg2.extras import execute_values

from auditoria.config import get_data_dir
from auditoria.db import conectar
from auditoria.regras import CAMPOS_OBRIGATORIOS


def calcular_id_lote(caminho: Path) -> int:
    digest = hashlib.sha256(Path(caminho).read_bytes()).hexdigest()
    return int(digest[:15], 16)


def _inserir_staging(
    tabela: str,
    registros: list[tuple[str | None, ...]],
    id_lote: int,
    arquivo_origem: str,
    dsn: str | None = None,
) -> int:
    dt_ingestao = datetime.now(timezone.utc).replace(tzinfo=None)
    cols = [*CAMPOS_OBRIGATORIOS, "id_lote", "arquivo_origem", "dt_ingestao"]
    rows = [(*reg, id_lote, arquivo_origem, dt_ingestao) for reg in registros]

    with conectar(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_xact_lock(%s)", (id_lote,))
            cur.execute(
                f"SELECT 1 FROM {tabela} WHERE id_lote = %s AND arquivo_origem = %s LIMIT 1",
                (id_lote, arquivo_origem),
            )
            if cur.fetchone() is not None:
                return 0
            if not rows:
                return 0
            sql = f"INSERT INTO {tabela} ({', '.join(cols)}) VALUES %s"
            execute_values(cur, sql, rows, page_size=5000)
    return len(rows)


def ingerir_erp(caminho: Path | str | None = None, dsn: str | None = None) -> int:
    path = Path(caminho) if caminho else get_data_dir() / "erp_despesas.csv"
    id_lote = calcular_id_lote(path)
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        registros = [tuple(row.get(c) for c in CAMPOS_OBRIGATORIOS) for row in reader]
    return _inserir_staging("staging.stg_despesa_erp", registros, id_lote, path.name, dsn=dsn)


def ingerir_api(caminho: Path | str | None = None, dsn: str | None = None) -> int:
    path = Path(caminho) if caminho else get_data_dir() / "api_despesas.json"
    id_lote = calcular_id_lote(path)
    dados = json.loads(path.read_text(encoding="utf-8"), parse_float=str, parse_int=str)
    registros = [
        tuple(None if item.get(c) is None else str(item.get(c)) for c in CAMPOS_OBRIGATORIOS)
        for item in dados
    ]
    return _inserir_staging("staging.stg_despesa_api", registros, id_lote, path.name, dsn=dsn)
