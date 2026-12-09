import csv
import json

from gerar_dados import gerar


def test_ingestao_fr01_nfr02_e_idempotencia_t06(banco_limpo, tmp_path):
    from auditoria.db import conectar
    from auditoria.ingestao import ingerir_api, ingerir_erp
    from auditoria.regras import CAMPOS_OBRIGATORIOS

    gerar(tmp_path)
    erp_csv = tmp_path / "erp_despesas.csv"
    api_json = tmp_path / "api_despesas.json"

    assert ingerir_erp(erp_csv, dsn=banco_limpo) == 100
    assert ingerir_api(api_json, dsn=banco_limpo) == 50

    # T-06 / NFR-01: reingestão do mesmo lote não duplica
    assert ingerir_erp(erp_csv, dsn=banco_limpo) == 0
    assert ingerir_api(api_json, dsn=banco_limpo) == 0

    with conectar(banco_limpo) as conn:
        with conn.cursor() as cur:
            cols_sql = ", ".join(CAMPOS_OBRIGATORIOS)

            cur.execute(f"SELECT {cols_sql} FROM staging.stg_despesa_erp ORDER BY id_stg")
            linhas_erp = cur.fetchall()
            assert len(linhas_erp) == 100
            with erp_csv.open("r", encoding="utf-8", newline="") as f:
                esperado_erp = [tuple(r[c] for c in CAMPOS_OBRIGATORIOS) for r in csv.DictReader(f)]
            assert linhas_erp == esperado_erp

            cur.execute(f"SELECT {cols_sql} FROM staging.stg_despesa_api ORDER BY id_stg")
            linhas_api = cur.fetchall()
            assert len(linhas_api) == 50
            raw_api = json.loads(api_json.read_text("utf-8"), parse_float=str, parse_int=str)
            esperado_api = [
                tuple(None if item.get(c) is None else str(item.get(c)) for c in CAMPOS_OBRIGATORIOS)
                for item in raw_api
            ]
            assert linhas_api == esperado_api

            # NFR-02: rastreabilidade
            for tab in ("staging.stg_despesa_erp", "staging.stg_despesa_api"):
                cur.execute(f"SELECT COUNT(*) FROM {tab} WHERE id_lote IS NULL OR arquivo_origem IS NULL")
                assert cur.fetchone()[0] == 0
