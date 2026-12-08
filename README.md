# Pipeline de Auditoria de Despesas

Pipeline de dados para ingestão, validação, deduplicação, reconciliação (ERP × API) e detecção de anomalias em despesas corporativas, com Star Schema em PostgreSQL e orquestração em Airflow.

## Como rodar

1. Subir Postgres e Airflow:
   ```powershell
   docker compose up -d
   ```
   Airflow UI: http://localhost:8081 (`admin` / `admin`).

2. Gerar os dados de teste e o gabarito em `data/`:
   ```powershell
   python src/gerar_dados.py
   ```

3. Rodar os testes:
   ```powershell
   python -m pytest
   ```
