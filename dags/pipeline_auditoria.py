"""DAG principal do pipeline de auditoria de despesas (T-18)."""
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator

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
from auditoria.db import aplicar_ddl
from auditoria.ingestao import ingerir_api, ingerir_erp
from auditoria.reconciliacao import reconciliar
from auditoria.spark_job import validar_e_deduplicar

default_args = {
    "owner": "auditoria",
    "retries": 2,
    "retry_delay": timedelta(minutes=1),
}

with DAG(
    dag_id="pipeline_auditoria",
    start_date=datetime(2026, 1, 1),
    schedule="@daily",
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    tags=["auditoria"],
) as dag:
    t_ddl = PythonOperator(task_id="criar_schema", python_callable=aplicar_ddl)

    t_erp = PythonOperator(task_id="ingerir_erp", python_callable=ingerir_erp)
    t_api = PythonOperator(task_id="ingerir_api", python_callable=ingerir_api)
    t_ref = PythonOperator(task_id="carregar_referencias", python_callable=carregar_referencias)
    t_data = PythonOperator(task_id="carregar_dim_data", python_callable=carregar_dim_data)

    t_spark = PythonOperator(
        task_id="validar_deduplicar_spark", python_callable=validar_e_deduplicar
    )
    t_rej = PythonOperator(task_id="publicar_rejeitados", python_callable=publicar_rejeitados)
    t_dims = PythonOperator(task_id="carregar_dimensoes", python_callable=carregar_dimensoes)
    t_fato = PythonOperator(task_id="carregar_fato", python_callable=carregar_fato)
    t_rec = PythonOperator(task_id="reconciliar", python_callable=reconciliar)

    t_dup = PythonOperator(task_id="flag_duplicidade", python_callable=marcar_duplicidade)
    t_out = PythonOperator(task_id="flag_outlier", python_callable=marcar_outlier)
    t_alc = PythonOperator(task_id="flag_fora_alcada", python_callable=marcar_fora_alcada)
    t_div = PythonOperator(task_id="flag_divergencia", python_callable=marcar_divergencia)
    t_frac = PythonOperator(task_id="flag_fracionamento", python_callable=marcar_fracionamento)

    (
        t_ddl
        >> [t_erp, t_api, t_ref, t_data]
        >> t_spark
        >> t_rej
        >> t_dims
        >> t_fato
        >> t_rec
        >> [t_dup, t_out, t_alc, t_div, t_frac]
    )
