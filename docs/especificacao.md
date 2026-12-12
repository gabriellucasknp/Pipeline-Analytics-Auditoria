# Especificação — Pipeline de Auditoria de Despesas

> Premissas (ajuste se for diferente): banco PostgreSQL, processamento distribuído com PySpark, orquestração com Apache Airflow, schemas `staging`, `dw` e `mart`. Valores em BRL.

## Arquitetura de processamento

1. **Ingestão (Python → `staging`):** carga idempotente por `id_lote` (SHA-256 do arquivo) de ERP (CSV) e API (JSON) em `staging.stg_despesa_erp` e `staging.stg_despesa_api` sem transformações.
2. **Validação e deduplicação (PySpark → `staging.wrk_*`):** leitura JDBC do staging, aplicação das regras de qualidade (FR-02) e deduplicação por `(origem, id_transacao_origem)` (FR-03), gravando `staging.wrk_rejeitados` e `staging.wrk_validos`.
3. **Modelagem dimensional e auditoria (SQL idempotente → `dw`):** publicação de `dw.rejeitados`, upserts nas 5 dimensões e na `dw.fato_despesa`, reconciliação ERP × API e marcação das 5 flags de anomalia.
4. **Camada de consumo (`mart` → Tableau):** view `mart.vw_auditoria_despesas` em SQL simples para consumo via Live Connection ou Extract (`.hyper`).

## 1. Objetivo

- **Problema:** a auditoria confere despesas manualmente, em planilhas soltas, e só descobre duplicidades, valores fora da alçada ou divergências entre ERP e banco/API muito depois do pagamento.
- **Solução:** um pipeline automático que junta as despesas do ERP e da API, limpa e valida os dados, marca 5 tipos de anomalia e entrega um Data Mart pronto para análise.
- **Quem usa:** a equipe de auditoria interna e os gestores financeiros, que consomem o dashboard no Tableau para priorizar o que investigar.

## 2. Requisitos

### Funcionais (FR)

| ID | Requisito | Prioridade |
|---|---|---|
| FR-01 | O sistema DEVE ingerir as despesas do ERP (CSV) e da API (JSON) em `staging`, gravando os valores exatamente como vieram (todas as colunas como texto), sem nenhuma transformação. | Alta |
| FR-02 | O sistema DEVE validar cada registro de staging contra as regras da Seção 3 e gravar os inválidos em `dw.rejeitados`, com o código do motivo, sem carregá-los no DW. | Alta |
| FR-03 | O sistema DEVE deduplicar as transações pela chave de negócio (`origem` + `id_transacao_origem`), mantendo só 1 linha por chave (a de `dt_ingestao` mais recente). | Alta |
| FR-04 | O sistema DEVE carregar um Star Schema com 1 fato (`dw.fato_despesa`) e 5 dimensões (`dim_data`, `dim_fornecedor`, `dim_centro_custo`, `dim_categoria`, `dim_aprovador`), e toda FK da fato deve existir na dimensão. | Alta |
| FR-05 | O sistema DEVE marcar na fato 5 flags de anomalia: duplicidade, outlier, fora de alçada, divergência e fracionamento, seguindo as regras da Seção 3.5. | Alta |
| FR-06 | O sistema DEVE reconciliar ERP × API pela chave `numero_documento` e classificar cada transação em `CONCILIADO`, `DIVERGENTE`, `SO_ERP` ou `SO_API`. | Alta |
| FR-07 | O sistema DEVE expor a view `mart.vw_auditoria_despesas`, com nomes de colunas legíveis, que o Tableau consegue ler com pushdown SQL (Live) ou Extract (`.hyper`). | Média |

### Não funcionais (NFR)

| ID | Requisito | Prioridade |
|---|---|---|
| NFR-01 | Idempotência: reexecutar o pipeline com o mesmo lote NÃO DEVE mudar a contagem de nenhuma tabela do DW. | Alta |
| NFR-02 | Rastreabilidade: toda linha de staging, rejeitados e fato DEVE ter `id_lote` e `arquivo_origem` não nulos. | Alta |
| NFR-03 | Reprocessável: cada task do Airflow DEVE poder ser executada sozinha (`airflow tasks test`) e terminar com sucesso, sem depender de estado em memória. | Média |
| NFR-04 | Performance: o Tableau conectado à view DEVE executar consultas SQL nativas (validável via Performance Recorder) ou Extract (`.hyper`) com refresh em até 2 minutos para 1 milhão de linhas. | Média |

## 3. Contratos de dados

Colunas técnicas presentes em toda tabela de staging, rejeitados e fato: `id_lote BIGINT NOT NULL`, `arquivo_origem TEXT NOT NULL`, `dt_ingestao TIMESTAMP NOT NULL`.

### 3.1 Staging

**`staging.stg_despesa_erp`** — grão: 1 linha = 1 linha do arquivo CSV do ERP, como veio.
**`staging.stg_despesa_api`** — grão: 1 linha = 1 registro JSON da API, como veio.

| Coluna | Tipo | Nulo? |
|---|---|---|
| id_transacao_origem | TEXT | sim |
| numero_documento | TEXT | sim |
| data_despesa | TEXT | sim |
| valor | TEXT | sim |
| cnpj_fornecedor | TEXT | sim |
| nome_fornecedor | TEXT | sim |
| cod_centro_custo | TEXT | sim |
| categoria | TEXT | sim |
| matricula_aprovador | TEXT | sim |
| + colunas técnicas | | não |

- Chave natural: nenhuma (aceita tudo). Chave substituta: `id_stg BIGSERIAL`.
- Regra: nenhuma validação; conteúdo idêntico à fonte.

### 3.2 Rejeitados

**`dw.rejeitados`** — grão: 1 linha = 1 registro de staging reprovado em 1 regra.

| Coluna | Tipo | Nulo? |
|---|---|---|
| id_rejeitado | BIGSERIAL | não |
| origem | TEXT (`ERP`/`API`) | não |
| id_stg | BIGINT | não |
| cod_motivo | TEXT | não |
| descricao_motivo | TEXT | não |
| registro_original | JSONB | não |
| + colunas técnicas | | não |

- Chave natural: (`origem`, `id_stg`, `cod_motivo`).
- Códigos de motivo: `VALOR_INVALIDO` (não numérico ou ≤ 0), `DATA_INVALIDA` (não converte ou é futura), `CNPJ_INVALIDO` (não tem 14 dígitos ou DV errado), `CAMPO_OBRIGATORIO_NULO`.

### 3.3 Dimensões

Todas têm chave substituta `sk_* INT` (identity) e uma linha `-1 = "Não informado"`.

| Tabela | Grão | Chave natural | Colunas (NOT NULL salvo indicação) | Regras |
|---|---|---|---|---|
| `dim_data` | 1 dia | `data` | sk_data INT (AAAAMMDD), data DATE, ano SMALLINT, mes SMALLINT, nome_mes TEXT, trimestre SMALLINT, dia_semana SMALLINT, fim_de_semana BOOL | cobre 2020-01-01 a 2030-12-31 |
| `dim_fornecedor` | 1 fornecedor | `cnpj` | sk_fornecedor, cnpj CHAR(14), nome TEXT | cnpj único, só dígitos |
| `dim_centro_custo` | 1 centro de custo | `cod_centro_custo` | sk_centro_custo, cod_centro_custo TEXT, nome TEXT (nulo ok) | código único |
| `dim_categoria` | 1 categoria | `nome_categoria` | sk_categoria, nome_categoria TEXT, limite_outlier NUMERIC(14,2) (nulo ok) | nome em maiúsculas, único |
| `dim_aprovador` | 1 aprovador | `matricula` | sk_aprovador, matricula TEXT, nome TEXT, valor_alcada NUMERIC(14,2) | valor_alcada > 0 |

### 3.4 Fato

**`dw.fato_despesa`** — grão: 1 linha = 1 transação de despesa única (após deduplicação), por origem.

| Coluna | Tipo | Nulo? |
|---|---|---|
| sk_despesa | BIGINT identity | não |
| origem | TEXT (`ERP`/`API`) | não |
| id_transacao_origem | TEXT | não |
| numero_documento | TEXT | não |
| sk_data, sk_fornecedor, sk_centro_custo, sk_categoria, sk_aprovador | INT (FK) | não |
| valor | NUMERIC(14,2) | não |
| flag_duplicidade, flag_outlier, flag_fora_alcada, flag_divergencia, flag_fracionamento | BOOLEAN | não (default false) |
| status_reconciliacao | TEXT | não |
| + colunas técnicas | | não |

- Chave natural: (`origem`, `id_transacao_origem`) — UNIQUE. Chave substituta: `sk_despesa`.
- Regras: `valor > 0`; data não futura; FKs existem nas dimensões; `status_reconciliacao IN ('CONCILIADO','DIVERGENTE','SO_ERP','SO_API')`.

### 3.5 Regras de anomalia (FR-05)

| Flag | Regra |
|---|---|
| duplicidade | mesma origem + mesmo fornecedor + mesmo valor + datas com diferença ≤ 3 dias, com `numero_documento` diferente |
| outlier | valor > Q3 + 1,5 × IQR dos valores da mesma categoria (ou > `limite_outlier`, se preenchido) |
| fora_alcada | valor > `valor_alcada` do aprovador (ou aprovador não cadastrado, `sk_aprovador = -1`) |
| divergencia | `status_reconciliacao = 'DIVERGENTE'` (marca os registros de ambos os lados, ERP e API) |
| fracionamento | mesma origem + mesmo fornecedor + mesmo aprovador em janela móvel de 7 dias corridos (`data` a `data + 6`), com ≥ 2 despesas onde cada despesa ≤ alçada, mas a soma > alçada |

### 3.6 Data Mart

**`mart.vw_auditoria_despesas`** — grão igual ao da fato; junta fato + 5 dimensões, com nomes de negócio (ex.: `Fornecedor`, `Valor`, `Centro de Custo`, `Qtd Anomalias`). Só SQL simples (sem funções que quebrem o folding).

## 4. Critérios de aceite

| ID | Dado | Quando | Então |
|---|---|---|---|
| FR-01 | um CSV com 100 linhas e um JSON com 50 registros | a ingestão roda | staging tem 100 + 50 linhas e cada valor é igual, texto a texto, ao da fonte |
| FR-02 | um lote com 5 registros inválidos plantados (1 de cada motivo + 1 com dois motivos) | a validação roda | `rejeitados` tem esses registros com o `cod_motivo` certo e nenhum deles está na fato |
| FR-03 | 3 linhas com a mesma `origem` + `id_transacao_origem` | a deduplicação roda | só 1 linha fica, a de `dt_ingestao` mais recente |
| FR-04 | staging válido carregado | a carga do DW roda | existem 1 fato e 5 dimensões, e a consulta de FKs órfãs retorna 0 linhas |
| FR-05 (duplicidade) | o gabarito com N duplicatas plantadas | a regra roda | recall = 100% e precisão ≥ 90% |
| FR-05 (outlier) | o gabarito com N outliers plantados | a regra roda | recall = 100% e precisão ≥ 90% |
| FR-05 (fora de alçada) | despesas de R$ 999, R$ 1.000 e R$ 1.001 para alçada de R$ 1.000 | a regra roda | só a de R$ 1.001 é marcada |
| FR-05 (divergência) | uma transação conciliada como DIVERGENTE | a regra roda | `flag_divergencia = true` |
| FR-05 (fracionamento) | 3 despesas de R$ 400 em 5 dias, mesmo fornecedor e aprovador com alçada de R$ 1.000 | a regra roda | as 3 são marcadas; 3 despesas iguais espalhadas em 30 dias não são |
| FR-06 | 4 documentos: igual nos dois lados, valor diferente, só no ERP, só na API | a reconciliação roda | recebem `CONCILIADO`, `DIVERGENTE`, `SO_ERP` e `SO_API`, nessa ordem |
| FR-07 | o DW carregado | consulto a view | ela retorna o mesmo número de linhas da fato e todas as colunas do contrato 3.6 |
| NFR-01 | a carga já rodou uma vez | rodo de novo com o mesmo lote | a contagem de todas as tabelas do DW não muda |
| NFR-02 | qualquer carga concluída | consulto staging, rejeitados e fato | 0 linhas com `id_lote` ou `arquivo_origem` nulo |
| NFR-03 | o DW já carregado | rodo cada task isoladamente com `airflow tasks test` | todas terminam com sucesso e o resultado final é igual |
| NFR-04 | o Tableau conectado à view | abro o Performance Recorder (Live) ou atualizo o Extract | consultas SQL nativas são executadas no Postgres e o refresh leva ≤ 2 min |

## 5. Plano de tarefas

O plano vivo, com status, fica em [progresso.md](progresso.md).

### Ciclo de cada tarefa
1. Releia o requisito e o critério de aceite.
2. Escreva o teste (ainda falha).
3. Implemente o mínimo para o teste passar.
4. Marque `[x]` em `docs/progresso.md`.
5. Faça commit no Git com o ID da tarefa (ex.: `git commit -m "T-03: ingestão ERP"`).

