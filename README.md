# Pipeline de Analytics para Governança e Auditoria Financeira

[![CI](https://github.com/gabriellucasknp/Pipeline-Analytics-Auditoria/actions/workflows/ci.yml/badge.svg)](https://github.com/gabriellucasknp/Pipeline-Analytics-Auditoria/actions/workflows/ci.yml)

Pipeline automatizado de engenharia de dados e analytics para **reconciliação de despesas corporativas (ERP × API)** e **detecção de anomalias financeiras**, construído com foco em rastreabilidade, idempotência e consumo analítico de alta performance.

## O que o projeto faz

- **Ingestão rastreável e idempotente:** carrega registros de ERP (CSV) e API (JSON) em `staging` como texto puro, com controle de lote por hash SHA-256 (`id_lote`) para evitar duplicações em reprocessamentos.
- **Validação e deduplicação distribuída (PySpark):** aplica regras de qualidade (campos obrigatórios, valor > 0, data válida, CNPJ com dígito verificador), encaminha registros inválidos para `dw.rejeitados` com motivo detalhado e deduplica transações pela chave de negócio.
- **Modelagem Star Schema (PostgreSQL):** persiste os dados em `dw.fato_despesa` e 5 dimensões (`dim_data`, `dim_fornecedor`, `dim_centro_custo`, `dim_categoria`, `dim_aprovador`), com integridade referencial e índices otimizados.
- **Reconciliação e auditoria automática:** cruza ERP × API (`CONCILIADO`, `DIVERGENTE`, `SO_ERP`, `SO_API`) e sinaliza 5 tipos de anomalia:
  - **Duplicidade** — mesma origem, fornecedor e valor em até 3 dias com documento diferente
  - **Outlier** — valor acima de Q3 + 1,5 × IQR da categoria (ou do `limite_outlier`)
  - **Fora de alçada** — valor acima da alçada do aprovador ou aprovador não cadastrado
  - **Divergência** — diferença de valor entre ERP e API para o mesmo documento
  - **Fracionamento** — despesas em janela móvel de 7 dias que, somadas, ultrapassam a alçada
- **Orquestração (Apache Airflow):** DAG `pipeline_auditoria` idempotente e reprocessável por tarefa (`airflow tasks test`).
- **Camada de consumo (Data Mart → Looker Studio):** view `mart.vw_auditoria_despesas` em SQL simples, pronta para o conector PostgreSQL do Looker Studio (ver [docs/looker_studio.md](docs/looker_studio.md)).

## Stack

`Python` • `PySpark` • `PostgreSQL` • `Apache Airflow` • `Docker` • `Pytest` • `GitHub Actions` • `Looker Studio`

## Estrutura

```
dags/            DAGs do Airflow
sql/ddl/         DDL idempotente (staging, dw, mart)
src/auditoria/   Ingestão, PySpark, carga DW, reconciliação e anomalias
src/gerar_dados.py  Gerador de dados sintéticos + gabarito de anomalias
tests/           Testes unitários e de integração
docs/            Especificação, plano de tarefas e guia de BI
```

## Como rodar

1. Construir a imagem (Airflow + Java 17 + PySpark + JDBC) e subir os containers:
   ```bash
   docker compose build
   docker compose up -d
   ```
   Airflow UI: http://localhost:8081 (`admin` / `admin`, apenas para desenvolvimento local).

2. Gerar os dados de teste e o gabarito em `data/`:
   ```bash
   python src/gerar_dados.py
   ```

3. Executar a DAG completa:
   ```bash
   docker compose exec -T airflow-scheduler airflow dags test pipeline_auditoria 2026-12-01
   ```

4. Rodar os testes:
   ```bash
   # suíte completa (Postgres dw_test + PySpark), dentro do container
   docker compose exec -T airflow-scheduler bash -c "cd /opt/airflow/project && python -m pytest"

   # apenas unitários, localmente
   python -m pytest
   ```

## CI/CD

O workflow [`ci.yml`](.github/workflows/ci.yml) roda em todo push e pull request para `main`:

| Job | O que valida |
|---|---|
| `lint` | `ruff` em `src`, `tests` e `dags` |
| `unit` | testes unitários puros |
| `integration` | suíte completa com PostgreSQL 16 (service container), Java 17 e PySpark |
| `docker` | build da imagem do Airflow (com cache) e validação do `docker-compose.yml` |

Dependências (pip, GitHub Actions e Docker) são atualizadas semanalmente pelo Dependabot.

## Documentação

- [Especificação (SDD)](docs/especificacao.md)
- [Plano de tarefas](docs/progresso.md)
- [Guia do dashboard no Looker Studio](docs/looker_studio.md)
