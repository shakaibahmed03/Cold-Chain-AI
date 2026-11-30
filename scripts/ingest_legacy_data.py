import os
import urllib.parse
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine

load_dotenv(override=True)

LEGACY_COLUMNS = {
    "timestamp": "TS_UTC",
    "vehicle_gps_latitude": "V_LAT",
    "vehicle_gps_longitude": "V_LON",
    "iot_temperature": "IOT_TEMP_VAL_C",
    "cargo_condition_status": "CGO_COND_CD",
    "risk_classification": "RISK_CLS_TXT",
    "delay_probability": "DELAY_PROB_DEC",
    "port_congestion_level": "PRT_CNG_LVL",
    "route_risk_level": "RT_RSK_IDX",
}

df = pd.read_csv(
    "data/raw/dynamic_supply_chain_logistics_dataset.csv"
)

df = df[list(LEGACY_COLUMNS)].rename(columns=LEGACY_COLUMNS)
df["SYS_INGEST_FLAG"] = "Y"

conn_str = (
    "DRIVER={ODBC Driver 18 for SQL Server};"
    f"SERVER={os.getenv('SQL_SERVER')};"
    f"DATABASE={os.getenv('SQL_DATABASE')};"
    f"UID={os.getenv('SQL_ADMIN_USER')};"
    f"PWD={os.getenv('SQL_ADMIN_PASSWORD')};"
    "Encrypt=yes;TrustServerCertificate=yes;"
)

engine = create_engine(
    "mssql+pyodbc:///?odbc_connect="
    + urllib.parse.quote_plus(conn_str),
    fast_executemany=True,
)


df.to_sql(
    "fleet_history",
    engine,
    schema="dbo",
    if_exists="replace",
    index=False,
    chunksize=1000
)

print(f"Loaded {len(df)} rows")