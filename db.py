import sqlite3
import pandas as pd

DB_PATH = "/Users/rishabhraizada/Desktop/AIonOS Uniform/Forcasting/database/uniform_master.db"


def execute_forecast_sql(sql: str) -> pd.Series:
    """
    Execute agent-generated SQL and return a monthly time series.
    SQL MUST return columns: month, issued_qty
    """

    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql(sql, conn)
    conn.close()

    if df.empty:
        raise ValueError("SQL returned no data for forecasting")

    if not {"month", "issued_qty"}.issubset(df.columns):
        raise ValueError("SQL must return 'month' and 'issued_qty' columns")

    df["month"] = pd.to_datetime(df["month"])
    df.set_index("month", inplace=True)

    # Enforce monthly frequency
    df = df.asfreq("MS")

    return df["issued_qty"]
