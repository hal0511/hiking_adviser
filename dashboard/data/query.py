# =============================================================================
# dashboard/data/query.py
# PostgreSQLへのクエリ責務のみを持つモジュール。
#
# 参照テーブル:
#   out.out_mountain_summary : 山リスト取得 + リスク情報
#   raw.weather_forecast     : 時間単位の天気データ（粒度切替用）
# =============================================================================

import logging
import os

import pandas as pd
import psycopg2

logger = logging.getLogger(__name__)


def _get_connection():
    return psycopg2.connect(
        host=os.environ["DB_HOST"],
        port=os.environ.get("DB_PORT", "5432"),
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        dbname=os.environ["DB_NAME"],
    )


def get_mountains() -> list[dict]:
    """
    登録済み山リストを返す（緯度経度・標高付き）。
    out.out_mountain_summaryからDISTINCTで取得。
    """
    sql = """
        SELECT DISTINCT
            mountain_name,
            latitude::float,
            longitude::float,
            elevation
        FROM out.out_mountain_summary
        ORDER BY mountain_name
    """
    conn = _get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql)
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]
    finally:
        conn.close()


def get_weather_data(mountain_names: list[str], granularity_hours: int = 1) -> pd.DataFrame:
    """
    指定した山の天気データを取得してDataFrameで返す。

    granularity_hoursで時間粒度を指定（1/3/6/12）。
    to_timestamp + floor(epoch / bucket_sec) でN時間バケットに集約する。

    返却カラム:
        mountain_name, time_bucket,
        temperature_2m(avg), temp_min, temp_max,
        snowfall(sum), windspeed_10m(max)
    """
    bucket_sec = granularity_hours * 3600
    sql = """
        SELECT
            mountain_name,
            to_timestamp(
                floor(extract(epoch from forecast_time) / %(bucket_sec)s) * %(bucket_sec)s
            ) AS time_bucket,
            AVG(temperature_2m)  AS temperature_2m,
            MIN(temperature_2m)  AS temp_min,
            MAX(temperature_2m)  AS temp_max,
            SUM(snowfall)        AS snowfall,
            MAX(windspeed_10m)   AS windspeed_10m
        FROM raw.weather_forecast
        WHERE mountain_name = ANY(%(names)s)
          AND forecast_time BETWEEN NOW() - INTERVAL '3 days'
                                AND NOW() + INTERVAL '7 days'
        GROUP BY mountain_name, time_bucket
        ORDER BY mountain_name, time_bucket
    """
    conn = _get_connection()
    try:
        return pd.read_sql(sql, conn, params={"bucket_sec": bucket_sec, "names": mountain_names})
    finally:
        conn.close()
