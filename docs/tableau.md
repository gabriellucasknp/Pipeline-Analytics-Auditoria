# Guia do Dashboard Tableau (T-20 / NFR-04)

## 1. Conexão ao PostgreSQL

1. No **Tableau Desktop**, em **Conectar → Para um Servidor**, escolha **PostgreSQL**.
   > Se o Tableau pedir o driver do PostgreSQL, baixe o **PostgreSQL JDBC Driver** (`postgresql-42.x.x.jar`) em https://jdbc.postgresql.org/download/ e coloque em `C:\Program Files\Tableau\Drivers`.
2. Preencha:
   - **Servidor:** `localhost`
   - **Porta:** `5432`
   - **Banco de dados:** `dw`
   - **Autenticação:** Nome de usuário e senha (`airflow` / `airflow`)
3. Em **Esquema**, selecione `mart` e arraste **apenas** a view `vw_auditoria_despesas` para a área de dados.

## 2. Live vs Extract e Performance (NFR-04)

- **Conexão em Tempo Real (Live):** o Tableau traduz os filtros e agregações direto para SQL no PostgreSQL (equivalente ao Query Folding). Para validar, use **Ajuda → Configurações e Desempenho → Iniciar Gravação de Desempenho** (*Performance Recorder*) e confira as queries SQL executadas.
- **Extração (Extract / `.hyper`):** ideal para máxima velocidade em grandes volumes (1M+ linhas com atualização bem abaixo de 2 minutos).

## 3. Campos Calculados (sintaxe Tableau)

Crie os seguintes **Campos Calculados** (*Análise → Criar Campo Calculado*):

```tableau
// Total Despesas
SUM([Valor])

// Qtd Transações
COUNT([ID Despesa])

// Qtd com Anomalia
SUM(IF [Qtd Anomalias] > 0 THEN 1 ELSE 0 END)

// % Anomalia
[Qtd com Anomalia] / [Qtd Transações]

// Valor em Risco
SUM(IF [Qtd Anomalias] > 0 THEN [Valor] ELSE 0 END)

// Por tipo de flag
// Qtd Duplicidade
SUM(IF [Flag Duplicidade] THEN 1 ELSE 0 END)

// Qtd Outlier
SUM(IF [Flag Outlier] THEN 1 ELSE 0 END)

// Qtd Fora de Alçada
SUM(IF [Flag Fora de Alçada] THEN 1 ELSE 0 END)

// Qtd Divergência (linhas sinalizadas)
SUM(IF [Flag Divergência] THEN 1 ELSE 0 END)

// Qtd Documentos Divergentes (sem contar ERP + API em dobro)
COUNTD(IF [Flag Divergência] THEN [Número Documento] END)

// Qtd Fracionamento
SUM(IF [Flag Fracionamento] THEN 1 ELSE 0 END)
```

## 4. Layout sugerido (3 dashboards)

1. **Visão Executiva:** BANs/KPIs (`Total Despesas`, `Qtd Transações`, `Qtd com Anomalia`, `% Anomalia`, `Valor em Risco`), série temporal mensal por `Data`, ranking de `Fornecedor` e `Centro de Custo` por `Valor em Risco`.
2. **Anomalias:** barras comparando as 5 flags (`Duplicidade`, `Outlier`, `Fora de Alçada`, `Divergência`, `Fracionamento`) + tabela detalhada com filtro `Qtd Anomalias > 0` e filtros rápidos por `Categoria` e `Aprovador`.
3. **Reconciliação ERP × API:** distribuição por `Status Reconciliação` (`CONCILIADO`, `DIVERGENTE`, `SO_ERP`, `SO_API`) + tabela de documentos divergentes (`Número Documento`, `Origem`, `Valor`, `Fornecedor`).

## 5. Insights automatizados no Tableau

- **Guia de Dados (Data Guide):** habilite no painel direito do dashboard para detectar outliers e explicações automáticas.
- **Explicar Dados (Explain Data):** clique em qualquer ponto/barra anômala (ex.: pico de `Valor em Risco`) → ícone de lâmpada para ver os principais fatores explicativos (`Categoria`, `Fornecedor`, `Aprovador`).
- **Ações de Filtro (Filter Actions):** configure clique nos gráficos de `Status Reconciliação` e `Categoria` para filtrar a tabela de auditoria.
