"""Validação e deduplicação distribuída em PySpark."""
import os
from datetime import date, datetime
from itertools import chain
from zoneinfo import ZoneInfo

from pyspark.sql import SparkSession, Window
from pyspark.sql import functions as F
from pyspark.sql.types import BooleanType

from auditoria.config import PROJECT_ROOT, get_spark_jars, jdbc_url
from auditoria.db import conectar
from auditoria.regras import CAMPOS_OBRIGATORIOS, MOTIVOS, cnpj_valido

_PADRAO_DECIMAL_2 = r"^[+-]?(\d+(\.\d{1,2})?|\.\d{1,2})$"


def criar_spark() -> SparkSession:
    src_dir = str(PROJECT_ROOT / "src")
    atual = os.environ.get("PYTHONPATH", "")
    partes = [p for p in atual.split(os.pathsep) if p]
    if src_dir not in partes:
        os.environ["PYTHONPATH"] = os.pathsep.join([src_dir, *partes])

    return (
        SparkSession.builder.appName("pipeline_auditoria")
        .master("local[2]")
        .config("spark.jars", get_spark_jars())
        .config("spark.executorEnv.PYTHONPATH", os.environ["PYTHONPATH"])
        .config("spark.driver.memory", "1g")
        .config("spark.sql.ansi.enabled", "false")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.shuffle.partitions", "4")
        .getOrCreate()
    )


def validar_e_deduplicar(
    dsn: str | None = None,
    data_referencia: date | None = None,
) -> tuple[int, int]:
    """Lê staging ERP/API via JDBC, valida regras e grava wrk_rejeitados e wrk_validos."""
    spark = criar_spark()
    url, props = jdbc_url(dsn)
    hoje_ref = (data_referencia or datetime.now(ZoneInfo("America/Sao_Paulo")).date()).isoformat()

    df_erp = spark.read.jdbc(url, "staging.stg_despesa_erp", properties=props).withColumn(
        "origem", F.lit("ERP")
    )
    df_api = spark.read.jdbc(url, "staging.stg_despesa_api", properties=props).withColumn(
        "origem", F.lit("API")
    )
    df = df_erp.unionByName(df_api)

    def _vazio(col_name: str):
        c = F.col(col_name)
        return c.isNull() | (F.trim(c) == "")

    cond_nulo = F.lit(False)
    for campo in CAMPOS_OBRIGATORIOS:
        cond_nulo = cond_nulo | _vazio(campo)

    valor_trim = F.trim(F.col("valor"))
    valor_dec = F.when(valor_trim.rlike(_PADRAO_DECIMAL_2), valor_trim.cast("decimal(14,2)"))
    data_dt = F.to_date(F.trim(F.col("data_despesa")), "yyyy-MM-dd")
    cnpj_trim = F.trim(F.col("cnpj_fornecedor"))
    cnpj_udf = F.udf(cnpj_valido, BooleanType())

    cond_valor = (~_vazio("valor")) & (valor_dec.isNull() | (valor_dec <= F.lit(0)))
    cond_data = (~_vazio("data_despesa")) & (
        data_dt.isNull() | (data_dt > F.lit(hoje_ref).cast("date"))
    )
    cond_cnpj = (~_vazio("cnpj_fornecedor")) & (~cnpj_udf(cnpj_trim))

    motivos_raw = F.array(
        F.when(cond_nulo, F.lit("CAMPO_OBRIGATORIO_NULO")),
        F.when(cond_valor, F.lit("VALOR_INVALIDO")),
        F.when(cond_data, F.lit("DATA_INVALIDA")),
        F.when(cond_cnpj, F.lit("CNPJ_INVALIDO")),
    )

    df_aval = (
        df.withColumn("_valor_dec", valor_dec)
        .withColumn("_data_dt", data_dt)
        .withColumn("_cnpj_trim", cnpj_trim)
        .withColumn("_id_tx_trim", F.trim(F.col("id_transacao_origem")))
        .withColumn("_motivos", F.filter(motivos_raw, lambda m: m.isNotNull()))
        .cache()
    )

    try:
        desc_map = F.create_map(
            *chain.from_iterable((F.lit(k), F.lit(v)) for k, v in MOTIVOS.items())
        )

        df_rej = (
            df_aval.filter(F.size("_motivos") > 0)
            .withColumn("cod_motivo", F.explode("_motivos"))
            .withColumn("descricao_motivo", desc_map[F.col("cod_motivo")])
            .withColumn(
                "registro_original",
                F.to_json(F.struct(*CAMPOS_OBRIGATORIOS), options={"ignoreNullFields": "false"}),
            )
            .select(
                "origem",
                "id_stg",
                "cod_motivo",
                "descricao_motivo",
                "registro_original",
                "id_lote",
                "arquivo_origem",
                "dt_ingestao",
            )
        )

        w_dedup = Window.partitionBy("origem", "_id_tx_trim").orderBy(
            F.col("dt_ingestao").desc(), F.col("id_stg").desc()
        )
        df_val = (
            df_aval.filter(F.size("_motivos") == 0)
            .withColumn("_rn", F.row_number().over(w_dedup))
            .filter(F.col("_rn") == 1)
            .select(
                "origem",
                "id_stg",
                F.col("_id_tx_trim").alias("id_transacao_origem"),
                F.trim(F.col("numero_documento")).alias("numero_documento"),
                F.col("_data_dt").alias("data_despesa"),
                F.col("_valor_dec").alias("valor"),
                F.col("_cnpj_trim").alias("cnpj"),
                F.trim(F.col("nome_fornecedor")).alias("nome_fornecedor"),
                F.trim(F.col("cod_centro_custo")).alias("cod_centro_custo"),
                F.upper(F.trim(F.col("categoria"))).alias("categoria"),
                F.trim(F.col("matricula_aprovador")).alias("matricula_aprovador"),
                "id_lote",
                "arquivo_origem",
                "dt_ingestao",
            )
        )

        df_rej.write.mode("overwrite").option("truncate", "true").jdbc(
            url, "staging.wrk_rejeitados", properties=props
        )
        df_val.write.mode("overwrite").option("truncate", "true").jdbc(
            url, "staging.wrk_validos", properties=props
        )
    finally:
        df_aval.unpersist()

    with conectar(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM staging.wrk_validos")
            qtd_val = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM staging.wrk_rejeitados")
            qtd_rej = cur.fetchone()[0]

    return qtd_val, qtd_rej
