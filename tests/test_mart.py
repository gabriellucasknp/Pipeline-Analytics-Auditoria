from datetime import datetime
from decimal import Decimal


def test_mart_view_fr07(banco_limpo):
    from auditoria.db import conectar

    dt_ing = datetime(2025, 6, 1, 10, 0, 0)
    with conectar(banco_limpo) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO dw.fato_despesa (
                    origem, id_transacao_origem, numero_documento,
                    sk_data, sk_fornecedor, sk_centro_custo, sk_categoria, sk_aprovador,
                    valor, flag_duplicidade, flag_outlier, status_reconciliacao,
                    id_lote, arquivo_origem, dt_ingestao
                ) VALUES ('ERP', 'E-M1', 'NF-M1', -1, -1, -1, -1, -1, %s, true, true, 'SO_ERP', 1, 'm.csv', %s)
                """,
                (Decimal("123.45"), dt_ing),
            )

            cur.execute("SELECT COUNT(*) FROM dw.fato_despesa")
            cnt_fato = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM mart.vw_auditoria_despesas")
            cnt_view = cur.fetchone()[0]
            assert cnt_view == cnt_fato == 1

            cur.execute("SELECT * FROM mart.vw_auditoria_despesas")
            colunas = [desc[0] for desc in cur.description]
            linha = dict(zip(colunas, cur.fetchone()))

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
    assert linha["Qtd Anomalias"] == 2
