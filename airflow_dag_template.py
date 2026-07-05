"""
Airflow DAG Template for World Cup Match Data ETL Pipeline
==========================================================
This is a template DAG showing how to automate the execution of `data_pipeline.py`
using Apache Airflow.

To use this DAG:
1. Ensure apache-airflow and pandas are installed in your Airflow environment.
2. Place this file in your Airflow `dags/` folder.
3. Make sure `data_pipeline.py` is in your Python path (or place it in `dags/` / custom plugins).
4. Update the directories below to point to your actual directories.
"""

from datetime import datetime, timedelta
from pathlib import Path
from airflow import DAG
from airflow.operators.python import PythonOperator

# Import the pipeline run function
# Ensure the folder containing data_pipeline.py is in Airflow's PYTHONPATH
try:
    from data_pipeline import run_pipeline
except ImportError:
    # Fallback to absolute/relative import or dynamic loading if needed
    import sys
    sys.path.append("/opt/airflow/dags")  # Adjust this to path of data_pipeline.py
    from data_pipeline import run_pipeline

# Define directories
WORKSPACE_PATH = Path("/opt/airflow/data/world_cup_project")  # Path to match folders
OUTPUT_PATH = WORKSPACE_PATH / "output"

default_args = {
    "owner": "airflow",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
}

def execute_etl():
    """
    Wrapper function to execute the ETL pipeline
    """
    run_pipeline(
        workspace_path=WORKSPACE_PATH,
        output_dir=OUTPUT_PATH
    )

# Define the DAG
with DAG(
    "world_cup_match_etl",
    default_args=default_args,
    description="ETL DAG to transform Sofascore match JSON data to Tabular formats",
    schedule_interval="@daily",  # Trigger daily or as desired
    start_date=datetime(2026, 7, 1),
    catchup=False,
    tags=["world_cup", "sofascore", "etl"],
) as dag:

    run_etl_task = PythonOperator(
        task_id="run_match_etl_pipeline",
        python_callable=execute_etl,
    )

    run_etl_task
