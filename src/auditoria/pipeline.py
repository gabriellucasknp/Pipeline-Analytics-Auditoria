"""Orquestração programática ponta a ponta (usada pelos testes de integração)."""
from pathlib import Path

from auditoria.anomalias import (
    marcar_divergencia,
    marcar_duplicidade,
    marcar_fora_alcada,
    marcar_fracionamento,
    marcar_outlier,
)
from auditoria.carga_dw import (
    carregar_dim_data,
    carregar_dimensoes,
    carregar_fato,
    carregar_referencias,
    publicar_rejeitados,
)
from auditoria.config import get_data_dir
from auditoria.db import aplicar_ddl
from auditoria.ingestao import ingerir_api, ingerir_erp
from auditoria.reconciliacao import reconciliar
from auditoria.spark_job import validar_e_deduplicar


def executar_tudo(data_dir: Path | str | None = None, dsn: str | None = None) -> None:
    base = Path(data_dir) if data_dir else get_data_dir()
    aplicar_ddl(dsn)
    ingerir_erp(base / "erp_despesas.csv", dsn=dsn)
    ingerir_api(base / "api_despesas.json", dsn=dsn)
    carregar_referencias(base, dsn=dsn)
    carregar_dim_data(dsn)
    validar_e_deduplicar(dsn)
    publicar_rejeitados(dsn)
    carregar_dimensoes(dsn)
    carregar_fato(dsn)
    reconciliar(dsn)
    marcar_duplicidade(dsn)
    marcar_outlier(dsn)
    marcar_fora_alcada(dsn)
    marcar_divergencia(dsn)
    marcar_fracionamento(dsn)
