from datetime import datetime
from decimal import Decimal


def test_reconciliacao_fr06(banco_limpo):
    from auditoria.db import conectar
    from auditoria.reconciliacao import reconciliar

    dt_ing = datetime(2025, 6, 1, 10, 0, 0)
    linhas = [
        ("ERP", "E1", "DOC-CONC", Decimal("100.00")),
        ("API", "A1", "DOC-CONC", Decimal("100.00")),
        ("ERP", "E2", "DOC-DIV", Decimal("200.00")),
        ("API", "A2", "DOC-DIV", Decimal("250.00")),
        ("ERP", "E3", "DOC-ERP", Decimal("300.00")),
        ("API", "A3", "DOC-API", Decimal("400.00")),
    ]

    with conectar(banco_limpo) as conn:
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO dw.fato_despesa (
                    origem, id_transacao_origem, numero_documento,
                    sk_data, sk_fornecedor, sk_centro_custo, sk_categoria, sk_aprovador,
                    valor, status_reconciliacao, id_lote, arquivo_origem, dt_ingestao
                ) VALUES (%s, %s, %s, -1, -1, -1, -1, -1, %s, 'SO_ERP', 1, 'teste', %s)
                """,
                [(o, i, doc, v, dt_ing) for o, i, doc, v in linhas],
            )

    reconciliar(banco_limpo)

    with conectar(banco_limpo) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT origem, numero_documento, status_reconciliacao FROM dw.fato_despesa ORDER BY id_transacao_origem"
            )
            status_map = {(o, doc): st for o, doc, st in cur.fetchall()}

    assert status_map[("ERP", "DOC-CONC")] == "CONCILIADO"
    assert status_map[("API", "DOC-CONC")] == "CONCILIADO"
    assert status_map[("ERP", "DOC-DIV")] == "DIVERGENTE"
    assert status_map[("API", "DOC-DIV")] == "DIVERGENTE"
    assert status_map[("ERP", "DOC-ERP")] == "SO_ERP"
    assert status_map[("API", "DOC-API")] == "SO_API"
