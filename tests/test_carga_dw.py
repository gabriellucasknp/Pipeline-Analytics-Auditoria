import random
from datetime import date, datetime
from decimal import Decimal

from gerar_dados import cnpj_valido, gerar


def test_dim_data_2020_a_2030(banco_limpo):
    from auditoria.carga_dw import carregar_dim_data
    from auditoria.db import conectar

    assert carregar_dim_data(banco_limpo) == 4018
    # Reexecução idempotente
    assert carregar_dim_data(banco_limpo) == 0

    with conectar(banco_limpo) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*), MIN(data), MAX(data) FROM dw.dim_data WHERE sk_data > 0")
            qtd, dt_min, dt_max = cur.fetchone()
            assert qtd == 4018
            assert dt_min == date(2020, 1, 1)
            assert dt_max == date(2030, 12, 31)


def test_dimensoes_fato_fks_e_idempotencia(banco_limpo, tmp_path):
    from auditoria.carga_dw import (
        carregar_dim_data,
        carregar_dimensoes,
        carregar_fato,
        carregar_referencias,
    )
    from auditoria.db import conectar

    gerar(tmp_path)
    carregar_dim_data(banco_limpo)
    carregar_referencias(tmp_path, dsn=banco_limpo)

    cnpj1 = cnpj_valido(random.Random(10))
    cnpj2 = cnpj_valido(random.Random(20))
    dt_ing = datetime(2025, 6, 1, 10, 0, 0)

    with conectar(banco_limpo) as conn:
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO staging.wrk_validos (
                    origem, id_stg, id_transacao_origem, numero_documento, data_despesa,
                    valor, cnpj, nome_fornecedor, cod_centro_custo, categoria,
                    matricula_aprovador, id_lote, arquivo_origem, dt_ingestao
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                [
                    ("ERP", 1, "ERP-1", "NF-1", date(2025, 3, 10), Decimal("250.00"),
                     cnpj1, "Forn 1", "CC100", "VIAGEM", "A001", 10, "erp.csv", dt_ing),
                    ("API", 1, "API-1", "NF-2", date(2025, 3, 11), Decimal("150.00"),
                     cnpj2, "Forn 2", "CC999", "NOVA_CAT", "DESCONHECIDO", 11, "api.json", dt_ing),
                ],
            )

    carregar_dimensoes(banco_limpo)
    carregar_fato(banco_limpo)
    # Reexecução idempotente
    carregar_referencias(tmp_path, dsn=banco_limpo)
    carregar_dimensoes(banco_limpo)
    carregar_fato(banco_limpo)

    with conectar(banco_limpo) as conn:
        with conn.cursor() as cur:
            # Aprovador desconhecido vai para -1 e não é criado na dimensão
            cur.execute("SELECT sk_aprovador FROM dw.fato_despesa WHERE id_transacao_origem = 'API-1'")
            assert cur.fetchone()[0] == -1
            cur.execute("SELECT COUNT(*) FROM dw.dim_aprovador WHERE matricula = 'DESCONHECIDO'")
            assert cur.fetchone()[0] == 0

            # Nenhuma FK órfã
            for fk, dim in [
                ("sk_data", "dw.dim_data"),
                ("sk_fornecedor", "dw.dim_fornecedor"),
                ("sk_centro_custo", "dw.dim_centro_custo"),
                ("sk_categoria", "dw.dim_categoria"),
                ("sk_aprovador", "dw.dim_aprovador"),
            ]:
                cur.execute(
                    f"""
                    SELECT COUNT(*) FROM dw.fato_despesa f
                    LEFT JOIN {dim} d ON d.{fk} = f.{fk}
                    WHERE d.{fk} IS NULL
                    """
                )
                assert cur.fetchone()[0] == 0

            # NFR-02 na fato
            cur.execute("SELECT COUNT(*) FROM dw.fato_despesa WHERE id_lote IS NULL OR arquivo_origem IS NULL")
            assert cur.fetchone()[0] == 0

            # Contagem estável
            cur.execute("SELECT COUNT(*) FROM dw.fato_despesa")
            assert cur.fetchone()[0] == 2
