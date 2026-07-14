from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator
from datetime import datetime, timedelta
import os

# Define default arguments for the DAG
default_args = {
    'owner': 'data_engineer',
    'depends_on_past': False,
    'start_date': datetime(2025, 1, 1),
    'email_on_failure': False,
    'email_on_retry': False,
    'retries': 1,
    'retry_delay': timedelta(minutes=5),
}

# Initialize the DAG
dag = DAG(
    'stock_pipeline_airflow',
    default_args=default_args,
    description='A Medallion Architecture Data Pipeline with AI Sentiment',
    schedule_interval='0 7 * * *', # Run daily at 7 AM
    catchup=False,
    tags=['finance', 'AI', 'ETL'],
)

# Project root path (adjust if necessary when deploying on Airflow server)
PROJECT_DIR = "D:/stock_pipeline"

# ---------------------------------------------------------
# BRONZE LAYER (Extract)
# ---------------------------------------------------------
extract_stocks = BashOperator(
    task_id='extract_yahoo_finance',
    bash_command=f'python {PROJECT_DIR}/scripts/extract/yahoo_finance.py',
    dag=dag,
)

extract_news = BashOperator(
    task_id='extract_news_api',
    bash_command=f'python {PROJECT_DIR}/scripts/extract/news_api.py',
    dag=dag,
)

# ---------------------------------------------------------
# SILVER LAYER (Transform + AI)
# ---------------------------------------------------------
transform_stocks = BashOperator(
    task_id='transform_clean_stocks',
    bash_command=f'python {PROJECT_DIR}/scripts/transform/clean_stock.py',
    dag=dag,
)

transform_news_ai = BashOperator(
    task_id='transform_clean_news_ai',
    bash_command=f'python {PROJECT_DIR}/scripts/transform/clean_news.py',
    dag=dag,
)

transform_company = BashOperator(
    task_id='transform_company_info',
    bash_command=f'python {PROJECT_DIR}/scripts/transform/company_info.py',
    dag=dag,
)

# ---------------------------------------------------------
# GOLD LAYER (Load)
# ---------------------------------------------------------
load_sqlite = BashOperator(
    task_id='load_gold_sqlite',
    bash_command=f'python {PROJECT_DIR}/scripts/load/load_sqlite.py',
    dag=dag,
)

# ---------------------------------------------------------
# DEFINE PIPELINE DEPENDENCIES
# ---------------------------------------------------------
# Extract phase runs first
[extract_stocks, extract_news] >> transform_stocks
extract_stocks >> transform_company
extract_news >> transform_news_ai

# All transforms must finish before loading
[transform_stocks, transform_news_ai, transform_company] >> load_sqlite
