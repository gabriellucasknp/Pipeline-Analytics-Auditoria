import csv
import json
import random

import pytest

from gerar_dados import CAMPOS, cnpj_valido, gerar


def _contagens_dw(dsn: str) -> dict[str, int]:
    from auditoria.db import conectar

    tabelas = [
        "dim_data", "dim_fornecedor", "dim_centro_custo",
        "dim_categoria", "dim_aprovador", "rejeitados", "fato_despesa",
    ]
    with conectar(dsn) as conn:
        with conn.cursor() as cur:
            res = {}
            for t in tabelas:
                cur.execute(f"SELECT COUNT(*) FROM dw.{t}")
                res[t] = cur.fetchone()[0]
            return res


def _reset_dw_test() -> str:
    from urllib.parse import urlparse

    from auditoria.config import get_dw_dsn
    from auditoria.db import aplicar_ddl, conectar

    dsn = get_dw_dsn()
    assert urlparse(dsn).path.lstrip("/").endswith("_test")
    with conectar(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute("DROP SCHEMA IF EXISTS staging, dw, mart CASCADE;")
    aplicar_ddl(dsn)
    return dsn


@pytest.fixture(scope="module")
def dw_gabarito(tmp_path_factory):
    pytest.importorskip("psycopg2")
    pytest.importorskip("pyspark")
    from auditoria.pipeline import executar_tudo

    dsn = _reset_dw_test()
    pasta = tmp_path_factory.mktemp("gabarito")
    gerar(pasta)

    executar_tudo(pasta, dsn=dsn)
    contagens_1 = _contagens_dw(dsn)

    # NFR-01: reexecutar com o mesmo lote não muda nenhuma contagem do DW
    executar_tudo(pasta, dsn=dsn)
    contagens_2 = _contagens_dw(dsn)
    assert contagens_1 == contagens_2

    return dsn, pasta


def _metricas(previsto: set, esperado: set) -> tuple[float, float]:
    tp = len(previsto & esperado)
    recall = tp / len(esperado) if esperado else 1.0
    precisao = tp / len(previsto) if previsto else 1.0
    return recall, precisao


def test_gabarito_duplicidade_e_outlier(dw_gabarito):
    from auditoria.db import conectar

    dsn, pasta = dw_gabarito
    with (pasta / "gabarito.csv").open("r", encoding="utf-8", newline="") as f:
        gab = list(csv.DictReader(f))

    with conectar(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT origem, id_transacao_origem FROM dw.fato_despesa WHERE flag_duplicidade"
            )
            dup_obt = set(cur.fetchall())
            cur.execute(
                "SELECT origem, id_transacao_origem FROM dw.fato_despesa WHERE flag_outlier"
            )
            out_obt = set(cur.fetchall())

    dup_esp = {(r["origem"], r["id_transacao_origem"]) for r in gab if r["anomalia"] == "DUPLICIDADE"}
    out_esp = {(r["origem"], r["id_transacao_origem"]) for r in gab if r["anomalia"] == "OUTLIER"}

    rec_dup, prec_dup = _metricas(dup_obt, dup_esp)
    assert rec_dup == 1.0
    assert prec_dup >= 0.9

    rec_out, prec_out = _metricas(out_obt, out_esp)
    assert rec_out == 1.0
    assert prec_out >= 0.9


def test_gabarito_alcada_divergencia_fracionamento_e_rejeitados(dw_gabarito):
    from auditoria.db import conectar

    dsn, pasta = dw_gabarito
    with (pasta / "gabarito.csv").open("r", encoding="utf-8", newline="") as f:
        gab = list(csv.DictReader(f))

    with conectar(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT origem, id_transacao_origem FROM dw.fato_despesa WHERE flag_fora_alcada"
            )
            alc_obt = set(cur.fetchall())

            cur.execute(
                "SELECT DISTINCT numero_documento FROM dw.fato_despesa WHERE flag_divergencia"
            )
            div_docs_obt = {r[0] for r in cur.fetchall()}

            cur.execute(
                "SELECT origem, id_transacao_origem FROM dw.fato_despesa WHERE flag_fracionamento"
            )
            frac_obt = set(cur.fetchall())

            cur.execute("SELECT id_transacao_origem FROM dw.fato_despesa")
            ids_fato = {r[0] for r in cur.fetchall()}

            cur.execute(
                "SELECT COUNT(*) FROM dw.fato_despesa WHERE id_lote IS NULL OR arquivo_origem IS NULL"
            )
            assert cur.fetchone()[0] == 0

    alc_esp = {(r["origem"], r["id_transacao_origem"]) for r in gab if r["anomalia"] == "FORA_ALCADA"}
    assert alc_obt == alc_esp

    div_docs_esp = {r["numero_documento"] for r in gab if r["anomalia"] == "DIVERGENCIA"}
    assert div_docs_obt == div_docs_esp

    frac_esp = {(r["origem"], r["id_transacao_origem"]) for r in gab if r["anomalia"] == "FRACIONAMENTO"}
    assert frac_obt == frac_esp

    invalidos = {r["id_transacao_origem"] for r in gab if r["anomalia"] == "INVALIDO"}
    assert not (invalidos & ids_fato)


def test_sintetico_criterios_exatos_spec(tmp_path):
    pytest.importorskip("psycopg2")
    pytest.importorskip("pyspark")
    from auditoria.db import conectar
    from auditoria.pipeline import executar_tudo

    dsn = _reset_dw_test()
    rng = random.Random(99)
    cnpjs = [cnpj_valido(rng) for _ in range(10)]

    def reg(idx, doc, dt, val, cnpj_i, aprov="A900", cat="SERVICOS"):
        return {
            "id_transacao_origem": f"ERP-{idx:03d}",
            "numero_documento": doc,
            "data_despesa": dt,
            "valor": f"{val:.2f}",
            "cnpj_fornecedor": cnpjs[cnpj_i],
            "nome_fornecedor": f"Forn {cnpj_i}",
            "cod_centro_custo": "CC100",
            "categoria": cat,
            "matricula_aprovador": aprov,
        }

    erp_rows = [
        # Fora de alçada: 999, 1000, 1001 para alçada 1000 + aprovador desconhecido (-1)
        reg(1, "NF-999", "2025-01-05", 999, 0),
        reg(2, "NF-1000", "2025-01-20", 1000, 1),
        reg(3, "NF-1001", "2025-02-05", 1001, 2),
        reg(13, "NF-DESC", "2025-02-15", 50, 2, aprov="INEXISTENTE"),
        # Fracionamento positivo: 3x 400 em 5 dias
        reg(4, "NF-FR1", "2025-03-01", 400, 3),
        reg(5, "NF-FR2", "2025-03-03", 400, 3),
        reg(6, "NF-FR3", "2025-03-05", 400, 3),
        # Fracionamento controle negativo: 3x 400 em 30 dias
        reg(7, "NF-OK1", "2025-04-01", 400, 4),
        reg(8, "NF-OK2", "2025-04-15", 400, 4),
        reg(9, "NF-OK3", "2025-04-30", 400, 4),
        # Reconciliação
        reg(10, "DOC-CONC", "2025-05-01", 100, 5),
        reg(11, "DOC-DIV", "2025-05-02", 200, 6),
        reg(12, "DOC-SO-ERP", "2025-05-03", 300, 7),
        # Controles de duplicidade (4 dias de diferença e mesmo doc não marcam) + limite_outlier
        reg(14, "NF-D4A", "2025-06-01", 550, 9, cat="LIM_CAT"),
        reg(15, "NF-D4B", "2025-06-05", 550, 9, cat="LIM_CAT"),
        reg(16, "NF-LIM-OK", "2025-06-10", 450, 9, cat="LIM_CAT"),
    ]
    api_rows = [
        {**reg(1, "DOC-CONC", "2025-05-01", 100, 5), "id_transacao_origem": "API-001", "valor": 100.0},
        {**reg(2, "DOC-DIV", "2025-05-02", 250, 6), "id_transacao_origem": "API-002", "valor": 250.0},
        {**reg(3, "DOC-SO-API", "2025-05-04", 400, 8), "id_transacao_origem": "API-003", "valor": 400.0},
    ]

    with (tmp_path / "erp_despesas.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        w.writeheader()
        w.writerows(erp_rows)
    (tmp_path / "api_despesas.json").write_text(json.dumps(api_rows), encoding="utf-8")
    with (tmp_path / "aprovadores.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["matricula", "nome", "valor_alcada"])
        w.writerow(["A900", "Eva Alcada", "1000"])
    with (tmp_path / "centros_custo.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["cod_centro_custo", "nome"])
        w.writerow(["CC100", "Financeiro"])

    executar_tudo(tmp_path, dsn=dsn)

    from auditoria.anomalias import marcar_outlier

    with conectar(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE dw.dim_categoria SET limite_outlier = 500.00 WHERE nome_categoria = 'LIM_CAT'"
            )
    marcar_outlier(dsn=dsn)

    with conectar(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id_transacao_origem, status_reconciliacao,
                       flag_fora_alcada, flag_divergencia, flag_fracionamento,
                       flag_duplicidade, flag_outlier, sk_aprovador
                FROM dw.fato_despesa
                """
            )
            dados = {r[0]: r[1:] for r in cur.fetchall()}

    # Fora de alçada: 1001 e aprovador desconhecido (-1)
    assert dados["ERP-001"][1] is False
    assert dados["ERP-002"][1] is False
    assert dados["ERP-003"][1] is True
    assert dados["ERP-013"][6] == -1 and dados["ERP-013"][1] is True

    # Duplicidade: 4 dias de diferença não marca; limite_outlier=500 marca 550 e não 450
    assert dados["ERP-014"][4] is False and dados["ERP-015"][4] is False
    assert dados["ERP-014"][5] is True and dados["ERP-015"][5] is True
    assert dados["ERP-016"][5] is False

    # Fracionamento: 3 em 5 dias marcadas, 3 em 30 dias não
    for k in ("ERP-004", "ERP-005", "ERP-006"):
        assert dados[k][3] is True
    for k in ("ERP-007", "ERP-008", "ERP-009"):
        assert dados[k][3] is False

    # Reconciliação + divergência
    assert dados["ERP-010"][0] == "CONCILIADO" and dados["ERP-010"][2] is False
    assert dados["API-001"][0] == "CONCILIADO" and dados["API-001"][2] is False
    assert dados["ERP-011"][0] == "DIVERGENTE" and dados["ERP-011"][2] is True
    assert dados["API-002"][0] == "DIVERGENTE" and dados["API-002"][2] is True
    assert dados["ERP-012"][0] == "SO_ERP"
    assert dados["API-003"][0] == "SO_API"
