"""Reconciliação entre despesas do ERP e da API por numero_documento."""
from auditoria.db import conectar


def reconciliar(dsn: str | None = None) -> int:
    sql = """
        UPDATE dw.fato_despesa f
        SET status_reconciliacao = CASE
            WHEN EXISTS (
                SELECT 1 FROM dw.fato_despesa o
                WHERE o.numero_documento = f.numero_documento
                  AND o.origem <> f.origem
                  AND o.valor <> f.valor
            ) THEN 'DIVERGENTE'
            WHEN EXISTS (
                SELECT 1 FROM dw.fato_despesa o
                WHERE o.numero_documento = f.numero_documento
                  AND o.origem <> f.origem
                  AND o.valor = f.valor
            ) THEN 'CONCILIADO'
            ELSE 'SO_' || f.origem
        END;
    """
    with conectar(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            return cur.rowcount
