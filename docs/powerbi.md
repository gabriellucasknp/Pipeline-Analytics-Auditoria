# Guia do Dashboard Power BI (T-20 / NFR-04)

## 1. Conexão ao PostgreSQL

1. No Power BI Desktop, clique em **Obter dados → Banco de dados PostgreSQL**.
   > Dependendo da versão do Power BI Desktop, pode ser necessário instalar o driver **Npgsql** (com a opção *Npgsql GAC Installation* marcada) e reiniciar o Power BI.
2. Preencha:
   - **Servidor:** `localhost:5432`
   - **Banco de dados:** `dw`
   - **Modo de conectividade:** `Importar` (ou `DirectQuery` para consulta em tempo real)
3. Credenciais (Banco de dados):
   - **Usuário:** `airflow`
   - **Senha:** `airflow`
4. No Navegador, selecione **apenas** a view `mart.vw_auditoria_despesas` e clique em **Transformar Dados**.

## 2. Validar Query Folding (NFR-04)

1. No Power Query, aplique filtros ou seleções simples (evite funções M sem tradução SQL).
2. Clique com o botão direito na **última etapa** em *Etapas Aplicadas*.
3. Confirme que **Exibir Consulta Nativa** está habilitado.
4. Clique em **Fechar e Aplicar** e valide que o refresh termina bem abaixo de 2 minutos.

## 3. Medidas DAX sugeridas

```dax
Total Despesas = SUM('vw_auditoria_despesas'[Valor])

Qtd Transações = COUNTROWS('vw_auditoria_despesas')

Qtd com Anomalia =
CALCULATE(
    COUNTROWS('vw_auditoria_despesas'),
    'vw_auditoria_despesas'[Qtd Anomalias] > 0
)

% Anomalia = DIVIDE([Qtd com Anomalia], [Qtd Transações], 0)

Valor em Risco =
CALCULATE(
    SUM('vw_auditoria_despesas'[Valor]),
    'vw_auditoria_despesas'[Qtd Anomalias] > 0
)

Qtd Duplicidade =
CALCULATE(COUNTROWS('vw_auditoria_despesas'), 'vw_auditoria_despesas'[Flag Duplicidade] = TRUE())

Qtd Outlier =
CALCULATE(COUNTROWS('vw_auditoria_despesas'), 'vw_auditoria_despesas'[Flag Outlier] = TRUE())

Qtd Fora de Alçada =
CALCULATE(COUNTROWS('vw_auditoria_despesas'), 'vw_auditoria_despesas'[Flag Fora de Alçada] = TRUE())

Qtd Divergência =
CALCULATE(COUNTROWS('vw_auditoria_despesas'), 'vw_auditoria_despesas'[Flag Divergência] = TRUE())

Qtd Fracionamento =
CALCULATE(COUNTROWS('vw_auditoria_despesas'), 'vw_auditoria_despesas'[Flag Fracionamento] = TRUE())
```

## 4. Layout sugerido (3 páginas)

1. **Visão Executiva:** cartões KPI (`Total Despesas`, `Qtd Transações`, `Qtd com Anomalia`, `% Anomalia`, `Valor em Risco`), série mensal por `Ano`/`Nome Mês`, ranking de `Fornecedor` e `Centro de Custo` por `Valor em Risco`.
2. **Anomalias:** gráfico de barras por tipo de flag (`Duplicidade`, `Outlier`, `Fora de Alçada`, `Divergência`, `Fracionamento`), tabela detalhada filtrável por `Categoria`, `Aprovador` e `Qtd Anomalias > 0`.
3. **Reconciliação ERP × API:** distribuição por `Status Reconciliação` (`CONCILIADO`, `DIVERGENTE`, `SO_ERP`, `SO_API`), tabela de documentos divergentes (`Número Documento`, `Origem`, `Valor`, `Fornecedor`).

## 5. Insights automatizados

- **Narrativa Inteligente (Smart Narrative):** adicionar na página *Visão Executiva* para resumir variações de `Valor em Risco` e `% Anomalia`.
- **Principais Influenciadores (Key Influencers):** analisar o que aumenta `Qtd Anomalias > 0` por `Categoria`, `Centro de Custo`, `Fornecedor` e `Aprovador`.
- **Árvore de Decomposição (Decomposition Tree):** decompor `Valor em Risco` por `Status Reconciliação` → `Categoria` → `Fornecedor` → `Aprovador`.
