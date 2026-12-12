# Passo a Passo Completo — Dashboard no Tableau (T-20 / NFR-04)

Este guia mostra como montar o painel de auditoria no **Tableau Desktop** (conectado direto ao PostgreSQL) ou no **Tableau Public** (via CSV exportado da view `mart.vw_auditoria_despesas`).

---

## 1. Conectar aos Dados

### Opção A — Tableau Desktop (PostgreSQL direto: Live ou Extract `.hyper`)

1. No **Tableau Desktop**, em **Conectar → Para um Servidor**, clique em **PostgreSQL**.
   > Se o Tableau pedir o driver JDBC, baixe o `postgresql-42.7.4.jar` em https://jdbc.postgresql.org/download/ e salve em `C:\Program Files\Tableau\Drivers`.
2. Preencha:
   - **Servidor:** `localhost`
   - **Porta:** `5432`
   - **Banco de dados:** `dw`
   - **Autenticação:** Nome de usuário e senha (`airflow` / `airflow`)
   - Deixe **Exigir SSL** desmarcado (ambiente Docker local).
3. Em **Esquema**, selecione `mart` e arraste a view `vw_auditoria_despesas` para a área de dados.
4. No canto superior direito, escolha:
   - **Tempo real (Live):** executa pushdown SQL direto no PostgreSQL (validável em *Ajuda → Configurações e Desempenho → Iniciar Gravação de Desempenho*).
   - **Extração (Extract `.hyper`):** extrai os dados em memória colunar de alta performance (refresh bem abaixo de 2 min).

### Opção B — Tableau Public (via Arquivo de Texto CSV)

1. No **Tableau Public**, em **Conectar → Em um arquivo**, escolha **Arquivo de texto** (*Text file*).
2. Selecione `vw_auditoria_despesas.csv` (gerado a partir de `mart.vw_auditoria_despesas`).
3. Confira os tipos das colunas na grade inferior:
   - `CNPJ Fornecedor`, `ID Despesa`, `ID Lote` → **Cadeia de caracteres (Abc)**
   - `Data` → **Data**
   - `Valor`, `Valor Alçada`, `Qtd Anomalias` → **Número (decimal / inteiro)**
   - `Flag Duplicidade`, `Flag Outlier`, `Flag Fora de Alçada`, `Flag Divergência`, `Flag Fracionamento` → **Booleano (T|F)**

---

## 2. Criar os Campos Calculados

Abra uma planilha (*Planilha 1*) e vá em **Análise → Criar Campo Calculado** para adicionar as métricas:

```tableau
// Total Despesas
SUM([Valor])

// Qtd Transações
COUNT([ID Despesa])

// Qtd com Anomalia
SUM(IF [Qtd Anomalias] > 0 THEN 1 ELSE 0 END)

// % Anomalia (formatar como Porcentagem)
[Qtd com Anomalia] / [Qtd Transações]

// Valor em Risco
SUM(IF [Qtd Anomalias] > 0 THEN [Valor] ELSE 0 END)

// Qtd Duplicidade
SUM(IF [Flag Duplicidade] THEN 1 ELSE 0 END)

// Qtd Outlier
SUM(IF [Flag Outlier] THEN 1 ELSE 0 END)

// Qtd Fora de Alçada
SUM(IF [Flag Fora de Alçada] THEN 1 ELSE 0 END)

// Qtd Divergência (linhas sinalizadas)
SUM(IF [Flag Divergência] THEN 1 ELSE 0 END)

// Qtd Docs Divergentes (documentos únicos sem contar ERP + API em dobro)
COUNTD(IF [Flag Divergência] THEN [Número Documento] END)

// Qtd Fracionamento
SUM(IF [Flag Fracionamento] THEN 1 ELSE 0 END)
```

---

## 3. Montar os 3 Dashboards

### Dashboard 1 — Visão Executiva
- **Cartões KPI (BANs):** planilha com *Nomes de medida* em Colunas e *Valores de medida* em Texto contendo `Total Despesas`, `Qtd Transações`, `Qtd com Anomalia`, `% Anomalia` e `Valor em Risco`.
- **Evolução Mensal (Linhas):** `MÊS(Data)` contínuo em Colunas × `Total Despesas` e `Valor em Risco` (eixo duplo sincronizado) em Linhas.
- **Top 10 Fornecedores em Risco (Barras horizontais):** `Valor em Risco` em Colunas × `Fornecedor` em Linhas (ordenado decrescente, filtro Top 10 por `Valor em Risco`).
- **Risco por Centro de Custo (Barras):** `Centro de Custo` × `Valor em Risco`.
- **Filtros interativos:** `Data`, `Origem`, `Categoria` e `Centro de Custo` aplicados a todas as planilhas do painel.

### Dashboard 2 — Auditoria de Anomalias
- **Comparativo por Tipo de Anomalia (Barras):** *Nomes de medida* em Linhas e *Valores de medida* em Colunas filtrando as 5 métricas (`Qtd Duplicidade`, `Qtd Outlier`, `Qtd Fora de Alçada`, `Qtd Divergência`, `Qtd Fracionamento`).
- **Tabela de Investigação:** `Data`, `Origem`, `Número Documento`, `Fornecedor`, `Categoria`, `Aprovador` em Linhas, exibindo `Valor`, `Valor Alçada` e `Qtd Anomalias`, com filtro `Qtd Anomalias >= 1`.
- **Filtros e Ações:** habilite **Usar como filtro** nos gráficos de Categoria/Fornecedor para filtrar a tabela ao clicar.

### Dashboard 3 — Reconciliação ERP × API
- **KPIs:** `Qtd Transações`, `Qtd Divergência` e `Qtd Docs Divergentes`.
- **Distribuição por Status (Barras ou Rosca):** `Status Reconciliação` (`CONCILIADO`, `DIVERGENTE`, `SO_ERP`, `SO_API`) × `Qtd Transações` e `Total Despesas` colorido por `Origem`.
- **Tabela de Documentos Divergentes:** filtro `Status Reconciliação = 'DIVERGENTE'`, exibindo `Número Documento`, `Origem`, `Data`, `Fornecedor`, `Aprovador` e `Valor` ordenado por `Número Documento` para comparar ERP e API lado a lado.

---

## 4. Insights Automatizados no Tableau

- **Guia de Dados (Data Guide):** ative no painel lateral para exibir explicações automáticas e detecção de valores extremos.
- **Explicar Dados (Explain Data):** clique em uma barra/ponto de alto `Valor em Risco` → ícone de lâmpada (*Explicar Dados*) para identificar quais categorias, fornecedores ou aprovadores explicam a anomalia.
