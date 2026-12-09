CREATE TABLE IF NOT EXISTS staging.stg_despesa_erp (
    id_stg BIGSERIAL PRIMARY KEY,
    id_transacao_origem TEXT,
    numero_documento TEXT,
    data_despesa TEXT,
    valor TEXT,
    cnpj_fornecedor TEXT,
    nome_fornecedor TEXT,
    cod_centro_custo TEXT,
    categoria TEXT,
    matricula_aprovador TEXT,
    id_lote BIGINT NOT NULL,
    arquivo_origem TEXT NOT NULL,
    dt_ingestao TIMESTAMP NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_stg_erp_lote
    ON staging.stg_despesa_erp (id_lote, arquivo_origem);

CREATE TABLE IF NOT EXISTS staging.stg_despesa_api (
    id_stg BIGSERIAL PRIMARY KEY,
    id_transacao_origem TEXT,
    numero_documento TEXT,
    data_despesa TEXT,
    valor TEXT,
    cnpj_fornecedor TEXT,
    nome_fornecedor TEXT,
    cod_centro_custo TEXT,
    categoria TEXT,
    matricula_aprovador TEXT,
    id_lote BIGINT NOT NULL,
    arquivo_origem TEXT NOT NULL,
    dt_ingestao TIMESTAMP NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_stg_api_lote
    ON staging.stg_despesa_api (id_lote, arquivo_origem);

CREATE TABLE IF NOT EXISTS staging.wrk_validos (
    origem TEXT NOT NULL,
    id_stg BIGINT NOT NULL,
    id_transacao_origem TEXT NOT NULL,
    numero_documento TEXT NOT NULL,
    data_despesa DATE NOT NULL,
    valor NUMERIC(14,2) NOT NULL,
    cnpj CHAR(14) NOT NULL,
    nome_fornecedor TEXT NOT NULL,
    cod_centro_custo TEXT NOT NULL,
    categoria TEXT NOT NULL,
    matricula_aprovador TEXT NOT NULL,
    id_lote BIGINT NOT NULL,
    arquivo_origem TEXT NOT NULL,
    dt_ingestao TIMESTAMP NOT NULL
);

CREATE TABLE IF NOT EXISTS staging.wrk_rejeitados (
    origem TEXT NOT NULL,
    id_stg BIGINT NOT NULL,
    cod_motivo TEXT NOT NULL,
    descricao_motivo TEXT NOT NULL,
    registro_original TEXT NOT NULL,
    id_lote BIGINT NOT NULL,
    arquivo_origem TEXT NOT NULL,
    dt_ingestao TIMESTAMP NOT NULL
);
