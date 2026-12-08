import csv
import json
from collections import Counter

from gerar_dados import gerar


def test_gabarito_lista_anomalias_plantadas(tmp_path):
    erp, api, gab = gerar(tmp_path)
    assert len(erp) == 100 and len(api) == 50  # FR-01
    c = Counter(g["anomalia"] for g in gab)
    assert c["INVALIDO"] == 6  # 5 registros, 1 com dois motivos
    assert c["DUPLICIDADE"] == 8 and c["OUTLIER"] == 3
    assert c["FORA_ALCADA"] == 1 and c["FRACIONAMENTO"] == 3
    assert c["DIVERGENCIA"] == 5 and c["SO_API"] == 10
    assert all(g["id_transacao_origem"] for g in gab)
    with open(tmp_path / "gabarito.csv", encoding="utf-8") as f:
        assert len(list(csv.DictReader(f))) == len(gab)
    assert len(json.loads((tmp_path / "api_despesas.json").read_text("utf-8"))) == 50


def test_deterministico(tmp_path):
    gerar(tmp_path / "a")
    gerar(tmp_path / "b")
    for nome in ("erp_despesas.csv", "api_despesas.json", "gabarito.csv"):
        assert (tmp_path / "a" / nome).read_bytes() == (tmp_path / "b" / nome).read_bytes()

