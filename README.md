# Pipeline de Analytics para Governança e Auditoria Financeira

Pipeline automatizado de engenharia de dados e analytics para reconciliação de despesas corporativas (ERP × API) e detecção de anomalias financeiras, com ingestão idempotente, processamento distribuído em **PySpark**, modelagem **Star Schema** em **PostgreSQL**, orquestração em **Apache Airflow** e camada de consumo preparada para **Looker Studio**.

## Arquitetura

- **Ingestão (`src/auditoria/ingestao.py`):** grava ERP e API como texto puro em `staging.stg_despesa_erp` e `staging.stg_despesa_api` com controle de lote por SHA-256.
- **Processamento distribuído (`src/auditoria/spark_job.py`):** PySpark 3.5.3 lê o staging via JDBC, valida regras (nulos, valor, data, CNPJ), deduplica por `(origem, id_transacao_origem)` e persiste `staging.wrk_rejeitados` e `staging.wrk_validos`.
- **Data Warehouse (`sql/ddl/`, `src/auditoria/carga_dw.py`):** Star Schema em `dw` (`fato_despesa`, `dim_data`, `dim_fornecedor`, `dim_centro_custo`, `dim_categoria`, `dim_aprovador`) + `dw.rejeitados`, tudo idempotente.
- **Reconciliação e Anomalias (`reconciliacao.py`, `anomalias.py`):** classifica `CONCILIADO`, `DIVERGENTE`, `SO_ERP`, `SO_API` e marca as 5 flags (`duplicidade`, `outlier`, `fora_alcada`, `divergencia`, `fracionamento`).
- **Orquestração (`dags/pipeline_auditoria.py`):** DAG diária idempotente, sem dependência de estado em memória (reprocessável por task).
- **Data Mart (`sql/ddl/03_mart.sql`):** view `mart.vw_auditoria_despesas` pronta para o Looker Studio (ver [docs/looker_studio.md](docs/looker_studio.md)).

## Como rodar

1. Construir a imagem (Airflow + Java 17 + PySpark + JDBC Postgres) e subir os containers:
   ```powershell
   docker compose build
   docker compose up -d
   ```
   Airflow UI: http://localhost:8081 (`admin` / `admin`).

2. Gerar os dados de teste e o gabarito em `data/`:
   ```powershell
   python src/gerar_dados.py
   ```

3. Executar a DAG completa via CLI (ou pela UI em `localhost:8081`):
   ```powershell
   docker compose exec -T airflow-scheduler airflow dags test pipeline_auditoria 2026-12-01
   ```

4. Rodar a suíte completa de testes (no container, com Postgres `dw_test` e PySpark):
   ```powershell
   docker compose exec -T airflow-scheduler bash -c "cd /opt/airflow/project && python -m pytest"
   ```
   Localmente (testes unitários puros; integração pula automaticamente):
   ```powershell
   python -m pytest
   ```
