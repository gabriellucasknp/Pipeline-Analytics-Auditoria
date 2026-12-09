"""Publicação de rejeitados e carga idempotente das dimensões e fato no DW."""
import csv
from decimal import Decimal
from pathlib import Path

from psycopg2.extras import execute_values

from auditoria.config import get_data_dir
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


def carregar_dim_data(dsn: str | None = None) -> int:
    sql = """
        INSERT INTO dw.dim_data (
            sk_data, data, ano, mes, nome_mes, trimestre, dia_semana, fim_de_semana
        )
        SELECT
            to_char(d, 'YYYYMMDD')::int,
            d,
            EXTRACT(YEAR FROM d)::smallint,
            EXTRACT(MONTH FROM d)::smallint,
            CASE EXTRACT(MONTH FROM d)::int
                WHEN 1 THEN 'Janeiro'
                WHEN 2 THEN 'Fevereiro'
                WHEN 3 THEN 'Março'
                WHEN 4 THEN 'Abril'
                WHEN 5 THEN 'Maio'
                WHEN 6 THEN 'Junho'
                WHEN 7 THEN 'Julho'
                WHEN 8 THEN 'Agosto'
                WHEN 9 THEN 'Setembro'
                WHEN 10 THEN 'Outubro'
                WHEN 11 THEN 'Novembro'
                WHEN 12 THEN 'Dezembro'
            END,
            EXTRACT(QUARTER FROM d)::smallint,
            EXTRACT(ISODOW FROM d)::smallint,
            EXTRACT(ISODOW FROM d) IN (6, 7)
        FROM generate_series(DATE '2020-01-01', DATE '2030-12-31', INTERVAL '1 day') AS g(d)
        ON CONFLICT (sk_data) DO NOTHING;
    """
    with conectar(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            return cur.rowcount


def carregar_referencias(data_dir: Path | str | None = None, dsn: str | None = None) -> None:
    base = Path(data_dir) if data_dir else get_data_dir()

    with (base / "aprovadores.csv").open("r", encoding="utf-8", newline="") as f:
        aprovadores = [
            (r["matricula"].strip(), r["nome"].strip(), Decimal(r["valor_alcada"]))
            for r in csv.DictReader(f)
        ]

    with (base / "centros_custo.csv").open("r", encoding="utf-8", newline="") as f:
        centros = [
            (r["cod_centro_custo"].strip(), r["nome"].strip() or None)
            for r in csv.DictReader(f)
        ]

    with conectar(dsn) as conn:
        with conn.cursor() as cur:
            if aprovadores:
                execute_values(
                    cur,
                    """
                    INSERT INTO dw.dim_aprovador (matricula, nome, valor_alcada)
                    VALUES %s
                    ON CONFLICT (matricula) DO UPDATE
                        SET nome = EXCLUDED.nome,
                            valor_alcada = EXCLUDED.valor_alcada
                    """,
                    aprovadores,
                )
            if centros:
                execute_values(
                    cur,
                    """
                    INSERT INTO dw.dim_centro_custo (cod_centro_custo, nome)
                    VALUES %s
                    ON CONFLICT (cod_centro_custo) DO UPDATE
                        SET nome = COALESCE(EXCLUDED.nome, dw.dim_centro_custo.nome)
                    """,
                    centros,
                )


def carregar_dimensoes(dsn: str | None = None) -> None:
    with conectar(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO dw.dim_fornecedor (cnpj, nome)
                SELECT DISTINCT ON (cnpj) cnpj, nome_fornecedor
                FROM staging.wrk_validos
                ORDER BY cnpj, dt_ingestao DESC, id_stg DESC
                ON CONFLICT (cnpj) DO UPDATE SET nome = EXCLUDED.nome;
                """
            )
            cur.execute(
                """
                INSERT INTO dw.dim_centro_custo (cod_centro_custo)
                SELECT DISTINCT cod_centro_custo
                FROM staging.wrk_validos
                ON CONFLICT (cod_centro_custo) DO NOTHING;
                """
            )
            cur.execute(
                """
                INSERT INTO dw.dim_categoria (nome_categoria)
                SELECT DISTINCT UPPER(TRIM(categoria))
                FROM staging.wrk_validos
                ON CONFLICT (nome_categoria) DO NOTHING;
                """
            )


def carregar_fato(dsn: str | None = None) -> int:
    sql = """
        INSERT INTO dw.fato_despesa (
            origem, id_transacao_origem, numero_documento,
            sk_data, sk_fornecedor, sk_centro_custo, sk_categoria, sk_aprovador,
            valor, status_reconciliacao, id_lote, arquivo_origem, dt_ingestao
        )
        SELECT
            v.origem,
            v.id_transacao_origem,
            v.numero_documento,
            COALESCE(d.sk_data, -1),
            COALESCE(f.sk_fornecedor, -1),
            COALESCE(cc.sk_centro_custo, -1),
            COALESCE(cat.sk_categoria, -1),
            COALESCE(ap.sk_aprovador, -1),
            v.valor,
            'SO_' || v.origem,
            v.id_lote,
            v.arquivo_origem,
            v.dt_ingestao
        FROM staging.wrk_validos v
        LEFT JOIN dw.dim_data d ON d.data = v.data_despesa
        LEFT JOIN dw.dim_fornecedor f ON f.cnpj = v.cnpj
        LEFT JOIN dw.dim_centro_custo cc ON cc.cod_centro_custo = v.cod_centro_custo
        LEFT JOIN dw.dim_categoria cat ON cat.nome_categoria = UPPER(TRIM(v.categoria))
        LEFT JOIN dw.dim_aprovador ap ON ap.matricula = v.matricula_aprovador
        ON CONFLICT (origem, id_transacao_origem) DO UPDATE SET
            numero_documento = EXCLUDED.numero_documento,
            sk_data = EXCLUDED.sk_data,
            sk_fornecedor = EXCLUDED.sk_fornecedor,
            sk_centro_custo = EXCLUDED.sk_centro_custo,
            sk_categoria = EXCLUDED.sk_categoria,
            sk_aprovador = EXCLUDED.sk_aprovador,
            valor = EXCLUDED.valor,
            id_lote = EXCLUDED.id_lote,
            arquivo_origem = EXCLUDED.arquivo_origem,
            dt_ingestao = EXCLUDED.dt_ingestao;
    """
    with conectar(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            return cur.rowcount
