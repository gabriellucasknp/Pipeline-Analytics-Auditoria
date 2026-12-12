"""T-02: gera dados de teste (ERP CSV, API JSON, referências) e o gabarito de anomalias.

Uso: python src/gerar_dados.py [pasta_saida]   (padrão: data/)
Determinístico (seed fixa): mesma execução -> mesmos arquivos.
"""
import csv
import json
import random
import sys
from datetime import date, timedelta
from pathlib import Path

SEED = 42
CAMPOS = ["id_transacao_origem", "numero_documento", "data_despesa", "valor",
          "cnpj_fornecedor", "nome_fornecedor", "cod_centro_custo", "categoria",
          "matricula_aprovador"]
CATEGORIAS = ["VIAGEM", "ALIMENTACAO", "MATERIAL", "SERVICOS", "TI"]
CENTROS = [("CC100", "Financeiro"), ("CC200", "Comercial"), ("CC300", "TI"),
           ("CC400", "Operacoes"), ("CC500", "RH")]
APROVADORES = [("A001", "Ana Lima", 50000), ("A002", "Bruno Reis", 50000),
               ("A003", "Carla Dias", 50000), ("A004", "Diego Melo", 50000),
               ("A900", "Eva Alcada", 1000), ("A901", "Fabio Fracao", 1000)]
INICIO = date(2025, 1, 1)


def cnpj_valido(rng):
    base = [rng.randint(0, 9) for _ in range(12)]
    for pesos in ([5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2],
                  [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]):
        r = sum(d * p for d, p in zip(base, pesos, strict=False)) % 11
        base.append(0 if r < 2 else 11 - r)
    return "".join(map(str, base))


def gerar(saida: Path):
    rng = random.Random(SEED)
    saida.mkdir(parents=True, exist_ok=True)
    fornecedores = [(cnpj_valido(rng), f"Fornecedor {i:02d} Ltda") for i in range(1, 31)]
    erp, gab = [], []
    seq = iter(range(1, 10_000))

    def reg(dia, valor, forn=None, aprov=None, cat=None, extra=None):
        n = next(seq)
        f = forn or rng.choice(fornecedores)
        r = {"id_transacao_origem": f"ERP-{n:05d}", "numero_documento": f"NF-{n:06d}",
             "data_despesa": (INICIO + timedelta(days=dia)).isoformat(),
             "valor": f"{valor:.2f}", "cnpj_fornecedor": f[0], "nome_fornecedor": f[1],
             "cod_centro_custo": rng.choice(CENTROS)[0],
             "categoria": cat or rng.choice(CATEGORIAS),
             "matricula_aprovador": aprov or rng.choice(APROVADORES[:4])[0]}
        r.update(extra or {})
        return r

    def anota(r, anomalia, detalhe, origem="ERP"):
        gab.append({"origem": origem, "id_transacao_origem": r["id_transacao_origem"],
                    "numero_documento": r["numero_documento"], "anomalia": anomalia,
                    "detalhe": detalhe})

    # 73 registros base "limpos": valores 50-5000, aprovadores com alçada 50k, datas em 2025
    base = [reg(rng.randint(0, 300), rng.uniform(50, 5000)) for _ in range(73)]
    erp += base

    # Inválidos (FR-02): 1 por motivo + 1 com dois motivos
    for extra, motivo in [({"valor": "abc"}, "VALOR_INVALIDO"),
                          ({"data_despesa": "2025-13-45"}, "DATA_INVALIDA"),
                          ({"cnpj_fornecedor": "12345678000100"}, "CNPJ_INVALIDO"),
                          ({"numero_documento": ""}, "CAMPO_OBRIGATORIO_NULO"),
                          ({"valor": "-10.00", "data_despesa": "2099-01-01"},
                           "VALOR_INVALIDO|DATA_INVALIDA")]:
        r = reg(rng.randint(0, 300), rng.uniform(50, 5000), extra=extra)
        erp.append(r)
        for m in motivo.split("|"):
            anota(r, "INVALIDO", m)

    # Chave de negócio repetida (FR-03): 2 cópias extras de um registro base
    for _ in range(2):
        erp.append(dict(base[0]))
    anota(base[0], "CHAVE_REPETIDA", "3 linhas com mesma origem+id_transacao_origem")

    # Duplicidade (FR-05): 4 pares mesmo fornecedor+valor, datas a 0-3 dias, doc diferente
    for k in range(4):
        f, v, d = fornecedores[k], round(rng.uniform(500, 3000), 2), 310 + k * 10
        for desloc in (0, k):
            r = reg(d + desloc, v, forn=f)
            erp.append(r)
            anota(r, "DUPLICIDADE", f"par {k + 1}: diferença {k} dia(s)")

    # Outlier (FR-05): 3 valores muito acima do IQR da categoria
    for k, cat in enumerate(["VIAGEM", "MATERIAL", "TI"]):
        r = reg(rng.randint(0, 300), 40000 + k * 5000, cat=cat)
        erp.append(r)
        anota(r, "OUTLIER", f"valor {r['valor']} na categoria {cat}")

    # Fora de alçada (FR-05): 999 / 1000 / 1001 para alçada 1000 (só 1001 é anomalia)
    for k, v in enumerate([999, 1000, 1001]):
        r = reg(k * 30, v, forn=fornecedores[10 + k], aprov="A900")
        erp.append(r)
        if v > 1000:
            anota(r, "FORA_ALCADA", "1001 > alçada 1000")

    # Fracionamento (FR-05): 3 despesas em 5 dias (soma > alçada) + controle negativo em 30 dias
    for dia, v in [(200, 400), (202, 410), (204, 395)]:
        r = reg(dia, v, forn=fornecedores[20], aprov="A901")
        erp.append(r)
        anota(r, "FRACIONAMENTO", "3 despesas em 5 dias, soma 1205 > alçada 1000")
    for dia in (100, 115, 130):  # espalhadas: NÃO é anomalia
        erp.append(reg(dia, 400, forn=fornecedores[21], aprov="A901"))

    # API (FR-06): 35 cópias conciliadas, 5 divergentes (valor diferente), 10 só na API
    api = []
    amostra = rng.sample(base[1:], 40)
    for i, b in enumerate(amostra):
        a = dict(b, id_transacao_origem=f"API-{i + 1:05d}")
        if i >= 35:
            a["valor"] = f"{float(b['valor']) + 100:.2f}"
            anota(a, "DIVERGENCIA", f"ERP {b['valor']} x API {a['valor']}", origem="API")
        api.append(a)
    for i in range(10):
        a = reg(rng.randint(0, 300), rng.uniform(50, 5000))
        a["id_transacao_origem"] = f"API-{41 + i:05d}"
        a["numero_documento"] = f"NFA-{i + 1:06d}"
        api.append(a)
        anota(a, "SO_API", "documento ausente no ERP", origem="API")
    docs_api = {a["numero_documento"] for a in api}
    for r in base:
        if r["numero_documento"] not in docs_api:
            anota(r, "SO_ERP", "documento ausente na API")

    # API: valores numéricos e datas como vêm do JSON (texto em staging)
    api_json = [{**a, "valor": float(a["valor"])} for a in api]

    with open(saida / "erp_despesas.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        w.writeheader()
        w.writerows(erp)
    (saida / "api_despesas.json").write_text(
        json.dumps(api_json, ensure_ascii=False, indent=2), encoding="utf-8")
    with open(saida / "aprovadores.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["matricula", "nome", "valor_alcada"])
        w.writerows(APROVADORES)
    with open(saida / "centros_custo.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["cod_centro_custo", "nome"])
        w.writerows(CENTROS)
    with open(saida / "gabarito.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["origem", "id_transacao_origem",
                                          "numero_documento", "anomalia", "detalhe"])
        w.writeheader()
        w.writerows(gab)
    return erp, api, gab


if __name__ == "__main__":
    pasta = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "data"
    e, a, g = gerar(pasta)
    print(f"ERP: {len(e)} linhas | API: {len(a)} registros | gabarito: {len(g)} anotações -> {pasta}")
