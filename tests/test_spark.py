import csv
from datetime import datetime
from decimal import Decimal

import pytest

from gerar_dados import cnpj_valido, gerar


def test_spark_validacao_fr02_gabarito(banco_limpo, tmp_path):
    pytest.importorskip("pyspark")
    import random
    from auditoria.carga_dw import publicar_rejeitados
    from auditoria.db import conectar
    from auditoria.ingestao import ingerir_api, ingerir_erp
    from auditoria.spark_job import validar_e_deduplicar

    assert random  # noqa: keep import clean
    gerar(tmp_path)
    ingerir_erp(tmp_path / "erp_despesas.csv", dsn=banco_limpo)
    ingerir_api(tmp_path / "api_despesas.json", dsn=banco_limpo)

    qtd_val, qtd_rej = validar_e_deduplicar(dsn=banco_limpo)
    assert qtd_rej == 6
    # 100 ERP + 50 API - 5 inválidos - 2 cópias da chave repetida = 143 válidos únicos
    assert qtd_val == 143

    inseridos = publicar_rejeitados(dsn=banco_limpo)
    assert inseridos == 6
    # Idempotência de rejeitados
    assert publicar_rejeitados(dsn=banco_limpo) == 0

    with (tmp_path / "gabarito.csv").open("r", encoding="utf-8", newline="") as f:
        esperado = {
            (r["id_transacao_origem"], r["detalhe"])
            for r in csv.DictReader(f)
            if r["anomalia"] == "INVALIDO"
        }

    with conectar(banco_limpo) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT registro_original->>'id_transacao_origem', cod_motivo FROM dw.rejeitados"
            )
            obtido = set(cur.fetchall())
            assert obtido == esperado

            cur.execute(
                "SELECT COUNT(*) FROM dw.rejeitados WHERE id_lote IS NULL OR arquivo_origem IS NULL"
            )
            assert cur.fetchone()[0] == 0


def test_spark_deduplicacao_fr03(banco_limpo):
    pytest.importorskip("pyspark")
    import random
    from auditoria.db import conectar
    from auditoria.spark_job import validar_e_deduplicar

    cnpj = cnpj_valido(random.Random(123))
    with conectar(banco_limpo) as conn:
        with conn.cursor() as cur:
            for dt, valor in [
                (datetime(2025, 5, 1, 10, 0, 0), "100.00"),
                (datetime(2025, 5, 1, 12, 0, 0), "300.00"),
                (datetime(2025, 5, 1, 11, 0, 0), "200.00"),
            ]:
                cur.execute(
                    """
                    INSERT INTO staging.stg_despesa_erp (
                        id_transacao_origem, numero_documento, data_despesa, valor,
                        cnpj_fornecedor, nome_fornecedor, cod_centro_custo, categoria,
                        matricula_aprovador, id_lote, arquivo_origem, dt_ingestao
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        "ERP-DUP-1", "NF-DUP-1", "2025-05-01", valor,
                        cnpj, "Fornecedor Teste", "CC100", "ti",
                        "A001", 1, "manual.csv", dt,
                    ),
                )

    qtd_val, qtd_rej = validar_e_deduplicar(dsn=banco_limpo)
    assert qtd_rej == 0
    assert qtd_val == 1

    with conectar(banco_limpo) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT valor, categoria FROM staging.wrk_validos")
            rows = cur.fetchall()
            assert rows == [(Decimal("300.00"), "TI")]
