# Progresso — Plano de Tarefas

Formato: **ID** (requisito) — Entrada → Saída | Pronto quando | Status

## Fase 0 — Ambiente
- [x] **T-00** (NFR-03) — `docker-compose.yml` vazio → Airflow + Postgres rodando | `localhost:8080` abre e uma DAG de teste aparece (UI em `localhost:8081`; 8080 ocupada por outro projeto)
- [x] **T-01** (todos) — nada → `pytest` configurado e pasta `tests/` | `pytest` roda com 1 teste trivial passando

## Fase 1 — Dados de teste (gabarito)
- [x] **T-02** (FR-02, FR-05, FR-06) — nada → script que gera CSV do ERP, JSON da API e `gabarito.csv` com inválidos, duplicatas, outliers, alçada, divergências e fracionamento plantados | o gabarito lista cada anomalia plantada com seu ID

## Fase 2 — Banco
- [x] **T-03** (FR-04) — Seção 3 → scripts DDL de `staging`, `dw` e `mart` | as tabelas criadas batem com o contrato (teste consulta `information_schema`)

## Fase 3 — Ingestão
- [x] **T-04** (FR-01, NFR-02) — CSV do ERP → `stg_despesa_erp` | critério FR-01 (lado ERP) e NFR-02 passam
- [x] **T-05** (FR-01, NFR-02) — JSON da API → `stg_despesa_api` | critério FR-01 (lado API) e NFR-02 passam
- [x] **T-06** (NFR-01) — mesmo lote ingerido duas vezes → staging sem duplicar | critério NFR-01 passa para o staging

## Fase 4 — Validação
- [x] **T-07** (FR-02) — staging → `dw.rejeitados` | critério FR-02 passa

## Fase 5 — Deduplicação
- [x] **T-08** (FR-03) — registros válidos → conjunto sem duplicar chave de negócio | critério FR-03 passa

## Fase 6 — Dimensões
- [x] **T-09** (FR-04) — calendário → `dim_data` | 2020–2030 carregado, 1 linha por dia
- [x] **T-10** (FR-04, NFR-01) — registros válidos → as outras 4 dimensões (com linha -1) | chaves naturais únicas; reexecução não duplica

## Fase 7 — Fato
- [x] **T-11** (FR-04, NFR-01, NFR-02) — válidos + dimensões → `fato_despesa` (upsert) | critério FR-04, NFR-01 e NFR-02 passam

## Fase 8 — Reconciliação
- [x] **T-12** (FR-06) — fato ERP × fato API → `status_reconciliacao` | critério FR-06 passa

## Fase 9 — Anomalias
- [x] **T-13** (FR-05) — fato → `flag_duplicidade` | critério FR-05 (duplicidade) passa
- [x] **T-14** (FR-05) — fato → `flag_outlier` | critério FR-05 (outlier) passa
- [x] **T-15** (FR-05) — fato + `dim_aprovador` → `flag_fora_alcada` | critério FR-05 (fora de alçada) passa
- [x] **T-16** (FR-05) — status da reconciliação → `flag_divergencia` | critério FR-05 (divergência) passa
- [x] **T-17** (FR-05) — fato → `flag_fracionamento` | critério FR-05 (fracionamento) passa

## Fase 10 — Orquestração
- [x] **T-18** (NFR-01, NFR-03) — tarefas T-04 a T-17 → DAG `pipeline_auditoria` | DAG roda verde de ponta a ponta duas vezes seguidas; critérios NFR-01 e NFR-03 passam

## Fase 11 — Data Mart e Looker Studio
- [x] **T-19** (FR-07) — DW → `mart.vw_auditoria_despesas` | critério FR-07 passa
- [ ] **T-20** (NFR-04) — view → dashboard no Looker Studio | critério NFR-04 passa (manual – ver `docs/looker_studio.md`)
