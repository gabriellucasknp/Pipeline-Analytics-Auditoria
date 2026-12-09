"""Detecção idempotente das 5 regras de anomalia sobre dw.fato_despesa."""
from auditoria.db import conectar


def _executar(sql: str, dsn: str | None = None) -> int:
    with conectar(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            return cur.rowcount


def marcar_duplicidade(dsn: str | None = None) -> int:
    return _executar(
        """
        UPDATE dw.fato_despesa SET flag_duplicidade = false;
        UPDATE dw.fato_despesa f
        SET flag_duplicidade = true
        FROM dw.dim_data df
        WHERE f.sk_data = df.sk_data
          AND f.sk_fornecedor <> -1
          AND f.sk_data <> -1
          AND EXISTS (
              SELECT 1
              FROM dw.fato_despesa o
              JOIN dw.dim_data do2 ON do2.sk_data = o.sk_data
              WHERE o.sk_despesa <> f.sk_despesa
                AND o.origem = f.origem
                AND o.sk_fornecedor = f.sk_fornecedor
                AND o.valor = f.valor
                AND o.numero_documento <> f.numero_documento
                AND o.sk_data <> -1
                AND ABS(df.data - do2.data) <= 3
          );
        """,
        dsn=dsn,
    )


def marcar_outlier(dsn: str | None = None) -> int:
    return _executar(
        """
        UPDATE dw.fato_despesa SET flag_outlier = false;
        WITH stats AS (
            SELECT
                f.sk_categoria,
                c.limite_outlier,
                percentile_cont(0.25) WITHIN GROUP (ORDER BY f.valor) AS q1,
                percentile_cont(0.75) WITHIN GROUP (ORDER BY f.valor) AS q3
            FROM dw.fato_despesa f
            JOIN dw.dim_categoria c ON c.sk_categoria = f.sk_categoria
            GROUP BY f.sk_categoria, c.limite_outlier
        ),
        limites AS (
            SELECT
                sk_categoria,
                COALESCE(limite_outlier::numeric, (q3 + 1.5 * (q3 - q1))::numeric) AS lim
            FROM stats
        )
        UPDATE dw.fato_despesa f
        SET flag_outlier = true
        FROM limites l
        WHERE f.sk_categoria = l.sk_categoria
          AND f.valor > l.lim;
        """,
        dsn=dsn,
    )


def marcar_fora_alcada(dsn: str | None = None) -> int:
    return _executar(
        """
        UPDATE dw.fato_despesa SET flag_fora_alcada = false;
        UPDATE dw.fato_despesa f
        SET flag_fora_alcada = true
        FROM dw.dim_aprovador a
        WHERE f.sk_aprovador = a.sk_aprovador
          AND f.sk_aprovador <> -1
          AND f.valor > a.valor_alcada;
        """,
        dsn=dsn,
    )


def marcar_divergencia(dsn: str | None = None) -> int:
    return _executar(
        """
        UPDATE dw.fato_despesa SET flag_divergencia = false;
        UPDATE dw.fato_despesa
        SET flag_divergencia = true
        WHERE status_reconciliacao = 'DIVERGENTE';
        """,
        dsn=dsn,
    )


def marcar_fracionamento(dsn: str | None = None) -> int:
    return _executar(
        """
        UPDATE dw.fato_despesa SET flag_fracionamento = false;
        WITH elegiveis AS (
            SELECT
                f.sk_despesa,
                f.origem,
                f.sk_fornecedor,
                f.sk_aprovador,
                d.data,
                f.valor,
                ap.valor_alcada
            FROM dw.fato_despesa f
            JOIN dw.dim_data d ON d.sk_data = f.sk_data
            JOIN dw.dim_aprovador ap ON ap.sk_aprovador = f.sk_aprovador
            WHERE f.sk_fornecedor <> -1
              AND f.sk_aprovador <> -1
              AND f.sk_data <> -1
              AND f.valor <= ap.valor_alcada
        ),
        janelas_suspeitas AS (
            SELECT
                a.origem,
                a.sk_fornecedor,
                a.sk_aprovador,
                a.data AS dt_ini
            FROM elegiveis a
            JOIN elegiveis b
              ON b.origem = a.origem
             AND b.sk_fornecedor = a.sk_fornecedor
             AND b.sk_aprovador = a.sk_aprovador
             AND b.data BETWEEN a.data AND a.data + 6
            GROUP BY a.sk_despesa, a.origem, a.sk_fornecedor, a.sk_aprovador, a.data, a.valor_alcada
            HAVING COUNT(*) >= 2 AND SUM(b.valor) > a.valor_alcada
        ),
        marcados AS (
            SELECT DISTINCT e.sk_despesa
            FROM janelas_suspeitas j
            JOIN elegiveis e
              ON e.origem = j.origem
             AND e.sk_fornecedor = j.sk_fornecedor
             AND e.sk_aprovador = j.sk_aprovador
             AND e.data BETWEEN j.dt_ini AND j.dt_ini + 6
        )
        UPDATE dw.fato_despesa f
        SET flag_fracionamento = true
        FROM marcados m
        WHERE f.sk_despesa = m.sk_despesa;
        """,
        dsn=dsn,
    )
