# Guia do Dashboard Looker Studio (T-20 / NFR-04)

## 1. Conexão ao PostgreSQL

> **Importante:** o Looker Studio roda na nuvem do Google, então não acessa `localhost:5432` diretamente. Para conectar ao Postgres local do Docker, exponha a porta `5432` com um túnel TCP (ex.: `ngrok tcp 5432` ou Cloudflare Tunnel) ou suba o banco em um servidor acessível.

1. No [Looker Studio](https://lookerstudio.google.com/), clique em **Criar → Fonte de dados**.
2. Selecione o conector **PostgreSQL**.
3. Preencha:
   - **Nome do host ou IP:** endereço do túnel/servidor (ex.: `0.tcp.sa.ngrok.io`)
   - **Porta:** porta do túnel (ou `5432` em servidor direto)
   - **Banco de dados:** `dw`
   - **Nome de usuário:** `airflow`
   - **Senha:** `airflow`
4. Clique em **Autenticar** e selecione a tabela/view `mart.vw_auditoria_despesas` (ou use **Consulta personalizada**: `SELECT * FROM mart.vw_auditoria_despesas`).

## 2. Performance e Cache (NFR-04)

- O conector PostgreSQL do Looker Studio envia filtros e agregações direto em SQL para o banco (onde os índices de `dw.fato_despesa` aceleram a consulta).
- Para painéis com alto volume ou acesso frequente, você também pode usar o conector **Extrair dados (Extract Data)** do próprio Looker Studio para agendar atualizações automáticas.

## 3. Campos Calculados (sintaxe Looker Studio)

Na fonte de dados, clique em **Adicionar um campo** para criar as métricas:

```sql
-- Total Despesas
SUM(Valor)

-- Qtd Transações
COUNT(ID Despesa)

-- Qtd com Anomalia
SUM(CASE WHEN Qtd Anomalias > 0 THEN 1 ELSE 0 END)

-- % Anomalia
SUM(CASE WHEN Qtd Anomalias > 0 THEN 1 ELSE 0 END) / COUNT(ID Despesa)

-- Valor em Risco
SUM(CASE WHEN Qtd Anomalias > 0 THEN Valor ELSE 0 END)

-- Qtd Duplicidade
SUM(CASE WHEN Flag Duplicidade THEN 1 ELSE 0 END)

-- Qtd Outlier
SUM(CASE WHEN Flag Outlier THEN 1 ELSE 0 END)

-- Qtd Fora de Alçada
SUM(CASE WHEN Flag Fora de Alçada THEN 1 ELSE 0 END)

-- Qtd Divergência (linhas sinalizadas)
SUM(CASE WHEN Flag Divergência THEN 1 ELSE 0 END)

-- Qtd Documentos Divergentes (sem contar ERP + API em dobro)
COUNT_DISTINCT(CASE WHEN Flag Divergência THEN Número Documento ELSE NULL END)

-- Qtd Fracionamento
SUM(CASE WHEN Flag Fracionamento THEN 1 ELSE 0 END)
```

## 4. Layout sugerido (3 páginas)

1. **Visão Executiva:**
   - **Visões gerais (Scorecards):** `Total Despesas`, `Qtd Transações`, `Qtd com Anomalia`, `% Anomalia`, `Valor em Risco`.
   - **Série temporal:** `Data` (agrupada por Ano/Mês) × `Valor` e `Valor em Risco`.
   - **Rankings (Gráfico de barras):** Top `Fornecedor` e `Centro de Custo` por `Valor em Risco`.
2. **Anomalias:**
   - **Gráfico de barras:** comparando as 5 métricas de flags (`Qtd Duplicidade`, `Qtd Outlier`, `Qtd Fora de Alçada`, `Qtd Divergência`, `Qtd Fracionamento`).
   - **Tabela detalhada:** com filtro fixo `Qtd Anomalias > 0` e controles suspensos por `Categoria` e `Aprovador`.
3. **Reconciliação ERP × API:**
   - **Gráfico de pizza/rosca:** `Status Reconciliação` (`CONCILIADO`, `DIVERGENTE`, `SO_ERP`, `SO_API`).
   - **Tabela de divergências:** filtro `Flag Divergência = true`, exibindo `Número Documento`, `Origem`, `Valor`, `Fornecedor` e `Aprovador`.
