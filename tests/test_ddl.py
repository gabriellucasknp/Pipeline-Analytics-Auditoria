from auditoria.regras import cnpj_valido


def test_cnpj_valido_local():
    assert not cnpj_valido("12345678000100")
    assert not cnpj_valido("00000000000000")
    assert not cnpj_valido("123")
    assert not cnpj_valido(None)


def test_ddl_contrato_tabelas_e_colunas(banco_limpo):
    from auditoria.db import aplicar_ddl, conectar

    esperado = {
        ("staging", "stg_despesa_erp"): {
            "id_stg", "id_transacao_origem", "numero_documento", "data_despesa", "valor",
            "cnpj_fornecedor", "nome_fornecedor", "cod_centro_custo", "categoria",
            "matricula_aprovador", "id_lote", "arquivo_origem", "dt_ingestao",
        },
        ("staging", "stg_despesa_api"): {
            "id_stg", "id_transacao_origem", "numero_documento", "data_despesa", "valor",
            "cnpj_fornecedor", "nome_fornecedor", "cod_centro_custo", "categoria",
            "matricula_aprovador", "id_lote", "arquivo_origem", "dt_ingestao",
        },
        ("dw", "rejeitados"): {
            "id_rejeitado", "origem", "id_stg", "cod_motivo", "descricao_motivo",
            "registro_original", "id_lote", "arquivo_origem", "dt_ingestao",
        },
        ("dw", "dim_data"): {
            "sk_data", "data", "ano", "mes", "nome_mes", "trimestre", "dia_semana", "fim_de_semana",
        },
        ("dw", "dim_fornecedor"): {"sk_fornecedor", "cnpj", "nome"},
        ("dw", "dim_centro_custo"): {"sk_centro_custo", "cod_centro_custo", "nome"},
        ("dw", "dim_categoria"): {"sk_categoria", "nome_categoria", "limite_outlier"},
        ("dw", "dim_aprovador"): {"sk_aprovador", "matricula", "nome", "valor_alcada"},
        ("dw", "fato_despesa"): {
            "sk_despesa", "origem", "id_transacao_origem", "numero_documento",
            "sk_data", "sk_fornecedor", "sk_centro_custo", "sk_categoria", "sk_aprovador",
            "valor", "flag_duplicidade", "flag_outlier", "flag_fora_alcada",
            "flag_divergencia", "flag_fracionamento", "status_reconciliacao",
            "id_lote", "arquivo_origem", "dt_ingestao",
        },
    }

    with conectar(banco_limpo) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT table_schema, table_name, column_name
                FROM information_schema.columns
                WHERE table_schema IN ('staging', 'dw', 'mart')
                """
            )
            colunas_por_tabela: dict[tuple[str, str], set[str]] = {}
            for schema, tabela, col in cur.fetchall():
                colunas_por_tabela.setdefault((schema, tabela), set()).add(col)

            for chave, cols in esperado.items():
                assert chave in colunas_por_tabela, f"Faltou tabela {chave}"
                assert cols <= colunas_por_tabela[chave], f"Colunas faltando em {chave}"

            for dim, sk in [
                ("dim_data", "sk_data"),
                ("dim_fornecedor", "sk_fornecedor"),
                ("dim_centro_custo", "sk_centro_custo"),
                ("dim_categoria", "sk_categoria"),
                ("dim_aprovador", "sk_aprovador"),
            ]:
                cur.execute(f"SELECT COUNT(*) FROM dw.{dim} WHERE {sk} = -1")
                assert cur.fetchone()[0] == 1

    # Idempotência do DDL
    aplicar_ddl(banco_limpo)
