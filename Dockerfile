FROM apache/airflow:2.10.4-python3.11
USER root
RUN apt-get update && apt-get install -y --no-install-recommends default-jre-headless curl && apt-get clean && rm -rf /var/lib/apt/lists/*
RUN mkdir -p /opt/spark-jars && curl -fsSL -o /opt/spark-jars/postgresql-42.7.4.jar https://jdbc.postgresql.org/download/postgresql-42.7.4.jar
ENV JAVA_HOME=/usr/lib/jvm/default-java
USER airflow
COPY requirements-airflow.txt /tmp/requirements-airflow.txt
RUN pip install --no-cache-dir -r /tmp/requirements-airflow.txt
