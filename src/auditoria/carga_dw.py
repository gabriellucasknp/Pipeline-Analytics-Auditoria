"""Publicação de rejeitados e carga idempotente das dimensões e fato no DW."""
from auditoria.db import conectar


def publicar_rejeitados(dsn: str | None = None) -> int:
    sql = """
        INSERT INTO dw.rejeitados (
            origem, id_stg, cod_motivo, descricao_motivo,
            registro_original, id_lote, arquivo_origem, dt_ingestao
        )
        SELECT
            origem, id_stg, cod_motivo, descricao_motivo,
            registro_original::jsonb, id_lote, arquivo_origem, dt_ingestao
        FROM staging.wrk_rejeitados
        ON CONFLICT (origem, id_stg, cod_motivo) DO NOTHING;
    """
    with conectar(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            return cur.rowcount
