import random
from datetime import datetime
from decimal import Decimal

from gerar_dados import cnpj_valido


def test_mart_view_fr07_e_indices(banco_limpo):
    from auditoria.carga_dw import carregar_dim_data
    from auditoria.db import conectar

    carregar_dim_data(banco_limpo)
    cnpj = cnpj_valido(random.Random(77))
    dt_ing = datetime(2025, 6, 1, 10, 0, 0)

    with conectar(banco_limpo) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO dw.dim_fornecedor (cnpj, nome) VALUES (%s, 'Fornecedor Real') RETURNING sk_fornecedor",
                (cnpj,),
            )
            sk_forn = cur.fetchone()[0]
            cur.execute(
                "INSERT INTO dw.dim_centro_custo (cod_centro_custo, nome) VALUES ('CC10', 'Operações') RETURNING sk_centro_custo"
            )
            sk_cc = cur.fetchone()[0]
            cur.execute(
                "INSERT INTO dw.dim_categoria (nome_categoria) VALUES ('TI') RETURNING sk_categoria"
            )
            sk_cat = cur.fetchone()[0]
            cur.execute(
                "INSERT INTO dw.dim_aprovador (matricula, nome, valor_alcada) VALUES ('A10', 'Gestor', 2000) RETURNING sk_aprovador"
            )
            sk_ap = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO dw.fato_despesa (
                    origem, id_transacao_origem, numero_documento,
                    sk_data, sk_fornecedor, sk_centro_custo, sk_categoria, sk_aprovador,
                    valor, flag_duplicidade, flag_outlier, flag_fora_alcada,
                    flag_divergencia, flag_fracionamento, status_reconciliacao,
                    id_lote, arquivo_origem, dt_ingestao
                ) VALUES (
                    'ERP', 'E-M1', 'NF-M1', 20250601, %s, %s, %s, %s,
                    %s, true, true, true, true, true, 'DIVERGENTE', 1, 'm.csv', %s
                )
                """,
                (sk_forn, sk_cc, sk_cat, sk_ap, Decimal("2500.00"), dt_ing),
            )

            cur.execute("SELECT COUNT(*) FROM dw.fato_despesa")
            cnt_fato = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM mart.vw_auditoria_despesas")
            cnt_view = cur.fetchone()[0]
            assert cnt_view == cnt_fato == 1

            cur.execute("SELECT * FROM mart.vw_auditoria_despesas")
            colunas = [desc[0] for desc in cur.description]
            linha = dict(zip(colunas, cur.fetchone(), strict=False))

            cur.execute(
                "SELECT indexname FROM pg_indexes WHERE schemaname = 'dw' AND tablename = 'fato_despesa'"
            )
            indices = {r[0] for r in cur.fetchall()}

    esperadas = {
        "ID Despesa", "Origem", "ID Transação Origem", "Número Documento",
        "Data", "Ano", "Mês", "Nome Mês", "Trimestre",
        "CNPJ Fornecedor", "Fornecedor", "Código Centro de Custo", "Centro de Custo",
        "Categoria", "Matrícula Aprovador", "Aprovador", "Valor Alçada", "Valor",
        "Status Reconciliação", "Flag Duplicidade", "Flag Outlier",
        "Flag Fora de Alçada", "Flag Divergência", "Flag Fracionamento",
        "Qtd Anomalias", "ID Lote", "Arquivo Origem",
    }
    assert set(colunas) == esperadas
    assert linha["Qtd Anomalias"] == 5
    assert linha["Fornecedor"] == "Fornecedor Real"
    assert linha["Centro de Custo"] == "Operações"
    assert linha["Categoria"] == "TI"
    assert linha["Aprovador"] == "Gestor"

    assert {
        "ix_fato_sk_data",
        "ix_fato_sk_fornecedor",
        "ix_fato_sk_centro_custo",
        "ix_fato_sk_categoria",
        "ix_fato_sk_aprovador",
        "ix_fato_num_doc",
    } <= indices
