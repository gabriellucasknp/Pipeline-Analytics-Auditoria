from datetime import datetime

from airflow import DAG
from airflow.operators.python import PythonOperator


def _ola():
    print("Airflow OK")


with DAG(
    dag_id="dag_teste",
    start_date=datetime(2026, 1, 1),
    schedule=None,
    catchup=False,
    tags=["fase0"],
) as dag:
    PythonOperator(task_id="ola", python_callable=_ola)

