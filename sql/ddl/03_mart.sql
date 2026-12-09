CREATE OR REPLACE VIEW mart.vw_auditoria_despesas AS
SELECT
    f.sk_despesa AS "ID Despesa",
    f.origem AS "Origem",
    f.id_transacao_origem AS "ID Transação Origem",
    f.numero_documento AS "Número Documento",
    d.data AS "Data",
    d.ano AS "Ano",
    d.mes AS "Mês",
    d.nome_mes AS "Nome Mês",
    d.trimestre AS "Trimestre",
    fo.cnpj AS "CNPJ Fornecedor",
    fo.nome AS "Fornecedor",
    cc.cod_centro_custo AS "Código Centro de Custo",
    cc.nome AS "Centro de Custo",
    cat.nome_categoria AS "Categoria",
    ap.matricula AS "Matrícula Aprovador",
    ap.nome AS "Aprovador",
    ap.valor_alcada AS "Valor Alçada",
    f.valor AS "Valor",
    f.status_reconciliacao AS "Status Reconciliação",
    f.flag_duplicidade AS "Flag Duplicidade",
    f.flag_outlier AS "Flag Outlier",
    f.flag_fora_alcada AS "Flag Fora de Alçada",
    f.flag_divergencia AS "Flag Divergência",
    f.flag_fracionamento AS "Flag Fracionamento",
    (
        f.flag_duplicidade::int
        + f.flag_outlier::int
        + f.flag_fora_alcada::int
        + f.flag_divergencia::int
        + f.flag_fracionamento::int
    ) AS "Qtd Anomalias",
    f.id_lote AS "ID Lote",
    f.arquivo_origem AS "Arquivo Origem"
FROM dw.fato_despesa f
INNER JOIN dw.dim_data d ON d.sk_data = f.sk_data
INNER JOIN dw.dim_fornecedor fo ON fo.sk_fornecedor = f.sk_fornecedor
INNER JOIN dw.dim_centro_custo cc ON cc.sk_centro_custo = f.sk_centro_custo
INNER JOIN dw.dim_categoria cat ON cat.sk_categoria = f.sk_categoria
INNER JOIN dw.dim_aprovador ap ON ap.sk_aprovador = f.sk_aprovador;
