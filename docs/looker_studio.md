# Passo a Passo Completo — Dashboard no Looker Studio / Data Studio (T-20)

Este guia mostra como montar o painel de auditoria do zero no **Looker Studio (Data Studio)** usando a view `mart.vw_auditoria_despesas`.

---

## Opção A (Recomendada e imediata) — Conectar via Upload de CSV

### 0. Exportar a view do PostgreSQL para CSV (caso precise atualizar o arquivo)

Com os containers rodando (`docker compose up -d`), gere o CSV atualizado:

```powershell
@'
import csv
from auditoria.db import conectar

with conectar() as conn:
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM mart.vw_auditoria_despesas ORDER BY 1")
        cols = [d[0] for d in cur.description]
        rows = cur.fetchall()

with open("/opt/airflow/project/data/vw_auditoria_despesas.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(cols)
    w.writerows(rows)
'@ | docker compose exec -T airflow-scheduler python -
```

### 1. Criar a Fonte de Dados

1. Acesse https://lookerstudio.google.com/ e clique em **Criar → Relatório** (ou **Fonte de dados**).
2. Na lista de conectores do Google, escolha **Upload de arquivo** (*File Upload*).
3. Clique para fazer upload e selecione `vw_auditoria_despesas.csv` (já salvo em `Downloads\vw_auditoria_despesas.csv`).
4. Aguarde o status mudar para **Processado** (verde) e clique em **Adicionar** / **Conectar** no canto inferior/superior direito.

### 2. Ajustar os Tipos de Dados dos Campos

Em **Recurso → Gerenciar fontes de dados adicionadas → Editar**, confira os tipos na coluna **Tipo**:

| Campo | Tipo correto | Agregação padrão |
|---|---|---|
| `Data` | **Data** (`AAAA-MM-DD`) | — |
| `Ano`, `Mês`, `Trimestre` | **Número** ou **Texto** | **Nenhum** |
| `CNPJ Fornecedor`, `ID Despesa`, `ID Lote` | **Texto** | — |
| `Valor`, `Valor Alçada` | **Moeda (BRL - R$)** ou **Número** | **Soma** |
| `Qtd Anomalias` | **Número** | **Soma** |
| `Flag Duplicidade`, `Flag Outlier`, `Flag Fora de Alçada`, `Flag Divergência`, `Flag Fracionamento` | **Booleano** | — |

---

## Opção B (Alternativa ao vivo) — Conector PostgreSQL via túnel TCP

> O Looker Studio roda na nuvem e não acessa `localhost` direto. Para conexão direta:
> 1. Rode `ngrok tcp 5432` no terminal (ex.: `tcp://0.tcp.sa.ngrok.io:14823`).
> 2. No conector **PostgreSQL** (aba **BÁSICO**), **desmarque** *Ativar SSL* e *Ativar autenticação do cliente*.
> 3. Informe Host (`0.tcp.sa.ngrok.io`), Porta (`14823`), Banco (`dw`), Usuário (`airflow`), Senha (`airflow`).
> 4. Autentique e selecione `vw_auditoria_despesas` (ou Consulta Personalizada: `SELECT * FROM mart.vw_auditoria_despesas`).

---

## 3. Criar os Campos Calculados

Dentro da fonte de dados, clique em **Adicionar um campo → Adicionar campo calculado** para cada métrica abaixo:

| Nome do Campo | Fórmula | Formato |
|---|---|---|
| `Total Despesas` | `SUM(Valor)` | Moeda (BRL) |
| `Qtd Transações` | `COUNT(ID Despesa)` | Número |
| `Qtd com Anomalia` | `SUM(CASE WHEN Qtd Anomalias > 0 THEN 1 ELSE 0 END)` | Número |
| `% Anomalia` | `SUM(CASE WHEN Qtd Anomalias > 0 THEN 1 ELSE 0 END) / COUNT(ID Despesa)` | Porcentagem (`%`) |
| `Valor em Risco` | `SUM(CASE WHEN Qtd Anomalias > 0 THEN Valor ELSE 0 END)` | Moeda (BRL) |
| `Qtd Duplicidade` | `SUM(CASE WHEN Flag Duplicidade THEN 1 ELSE 0 END)` | Número |
| `Qtd Outlier` | `SUM(CASE WHEN Flag Outlier THEN 1 ELSE 0 END)` | Número |
| `Qtd Fora de Alçada` | `SUM(CASE WHEN Flag Fora de Alçada THEN 1 ELSE 0 END)` | Número |
| `Qtd Divergência` | `SUM(CASE WHEN Flag Divergência THEN 1 ELSE 0 END)` | Número |
| `Qtd Docs Divergentes` | `COUNT_DISTINCT(CASE WHEN Flag Divergência THEN Número Documento ELSE NULL END)` | Número |
| `Qtd Fracionamento` | `SUM(CASE WHEN Flag Fracionamento THEN 1 ELSE 0 END)` | Número |

> *Dica:* se alguma coluna `Flag ...` tiver ficado como **Texto** em vez de **Booleano**, use `CASE WHEN Flag Duplicidade = "True" THEN 1 ELSE 0 END`.

---

## 4. Montar as 3 Páginas do Relatório

No menu superior, use **Página → Nova página** para criar 3 páginas:

### Página 1 — Visão Executiva
1. **Controles de filtro no topo** (*Adicionar um controle*):
   - **Controle de período:** campo `Data`.
   - **Lista suspensa (3x):** `Origem`, `Categoria` e `Centro de Custo`.
2. **5 Cartões de Visão Geral (Scorecards)** (*Adicionar um gráfico → Visão geral*):
   - Um cartão para cada métrica: `Total Despesas`, `Qtd Transações`, `Qtd com Anomalia`, `% Anomalia` e `Valor em Risco`.
3. **Evolução Mensal (Gráfico de série temporal ou linhas):**
   - **Dimensão:** `Data` (tipo alterado no gráfico para *Ano e mês*).
   - **Métricas:** `Total Despesas` e `Valor em Risco`.
4. **Top Fornecedores em Risco (Gráfico de barras horizontais):**
   - **Dimensão:** `Fornecedor`.
   - **Métrica:** `Valor em Risco` (ordenar decrescente, limite 10 barras).
5. **Risco por Centro de Custo (Gráfico de colunas/barras):**
   - **Dimensão:** `Centro de Custo`.
   - **Métrica:** `Valor em Risco`.

---

### Página 2 — Auditoria de Anomalias
1. **Controles no topo:** listas suspensas para `Categoria`, `Aprovador` e `Fornecedor`.
2. **Comparativo por Tipo de Anomalia (Gráfico de barras):**
   - **Dimensão:** deixe sem dimensão (ou use `Origem`).
   - **Métricas:** `Qtd Duplicidade`, `Qtd Outlier`, `Qtd Fora de Alçada`, `Qtd Divergência` e `Qtd Fracionamento`.
3. **Tabela de Investigação (*Adicionar um gráfico → Tabela*):**
   - **Dimensões:** `Data`, `Origem`, `Número Documento`, `Fornecedor`, `Categoria`, `Aprovador`.
   - **Métricas:** `Valor`, `Valor Alçada`, `Qtd Anomalias` (ordenar por `Qtd Anomalias` decrescente e depois `Valor` decrescente).
   - **Filtro da tabela** (*Adicionar um filtro*): `Incluir` → `Qtd Anomalias` → `Maior que (> )` → `0` (assim só aparecem despesas suspeitas).

---

### Página 3 — Reconciliação ERP × API
1. **Cartões no topo (Scorecards):**
   - `Qtd Transações`, `Qtd Divergência` (linhas) e `Qtd Docs Divergentes` (documentos únicos).
2. **Distribuição de Status (Gráfico de rosca):**
   - **Dimensão:** `Status Reconciliação`.
   - **Métrica:** `Qtd Transações`.
3. **Valor por Status e Origem (Gráfico de barras empilhadas):**
   - **Dimensão:** `Status Reconciliação`.
   - **Dimensão detalhada:** `Origem`.
   - **Métrica:** `Total Despesas`.
4. **Tabela de Documentos Divergentes (Tabela):**
   - **Dimensões:** `Número Documento`, `Origem`, `Data`, `Fornecedor`, `Aprovador`.
   - **Métrica:** `Valor` (ordenar por `Número Documento` crescente para ver o par ERP e API lado a lado).
   - **Filtro da tabela:** `Incluir` → `Status Reconciliação` → `Igual a (=)` → `DIVERGENTE`.
