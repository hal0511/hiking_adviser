# =============================================================================
# dashboard/data/query.py
# PostgreSQLへのクエリ責務のみを持つモジュール。
#
# 参照テーブル:
#   raw.mountains        : 山マスター（ユーザー追加を含む）
#   raw.weather_forecast : 時間単位の天気データ（粒度切替用）
# =============================================================================

import logging
import os
from datetime import datetime, timezone

import pandas as pd
import psycopg2
import requests
from psycopg2.extras import execute_values

logger = logging.getLogger(__name__)

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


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

    raw.mountains から取得する。
    ユーザーがダッシュボードから追加した山もここに入っている。
    """
    sql = """
        SELECT
            name AS mountain_name,
            latitude::float,
            longitude::float,
            elevation
        FROM raw.mountains
        ORDER BY name
    """
    conn = _get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql)
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]
    finally:
        conn.close()


def add_mountain(name: str, lat: float, lon: float, elevation: int) -> None:
    """
    山マスターに山を追加する。
    同名の山が既にあれば座標・標高を更新する（upsert）。
    """
    conn = _get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO raw.mountains (name, latitude, longitude, elevation)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (name) DO UPDATE SET
                        latitude  = EXCLUDED.latitude,
                        longitude = EXCLUDED.longitude,
                        elevation = EXCLUDED.elevation
                """, (name, lat, lon, elevation))
    finally:
        conn.close()


def delete_mountain(name: str) -> None:
    """
    山マスターから山を削除し、対応する天気データも合わせて削除する。
    """
    conn = _get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM raw.weather_forecast WHERE mountain_name = %s", (name,))
                cur.execute("DELETE FROM raw.mountains WHERE name = %s", (name,))
    finally:
        conn.close()


def fetch_and_store_weather(name: str, lat: float, lon: float, elevation: int) -> int:
    """
    ダッシュボードから山を追加した直後に呼ぶ。
    Open-Meteo API から天気データを取得して raw.weather_forecast に保存する。

    Returns:
        保存したレコード数
    """
    params = {
        "latitude": lat,
        "longitude": lon,
        "elevation": elevation,
        "hourly": "temperature_2m,precipitation,precipitation_probability,snowfall,snow_depth,windspeed_10m,winddirection_10m,weathercode,cloudcover_low,cloudcover_mid,cloudcover_high",
        "wind_speed_unit": "ms",
        "timezone": "Asia/Tokyo",
        "past_days": 3,
        "forecast_days": 7,
    }
    resp = requests.get(OPEN_METEO_URL, params=params, timeout=30)
    resp.raise_for_status()
    hourly = resp.json()["hourly"]

    fetched_at = datetime.now(timezone.utc).isoformat()
    columns = [
        "mountain_name", "latitude", "longitude", "elevation",
        "forecast_time", "temperature_2m", "precipitation",
        "precipitation_probability",
        "snowfall", "snow_depth", "windspeed_10m", "winddirection_10m",
        "weathercode", "cloudcover_low", "cloudcover_mid", "cloudcover_high",
        "fetched_at",
    ]
    values = [
        (name, lat, lon, elevation,
         hourly["time"][i],
         hourly["temperature_2m"][i],
         hourly["precipitation"][i],
         hourly["precipitation_probability"][i],
         hourly["snowfall"][i],
         hourly["snow_depth"][i],
         hourly["windspeed_10m"][i],
         hourly["winddirection_10m"][i],
         hourly["weathercode"][i],
         hourly["cloudcover_low"][i],
         hourly["cloudcover_mid"][i],
         hourly["cloudcover_high"][i],
         fetched_at)
        for i in range(len(hourly["time"]))
    ]

    conn = _get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                update_cols = [c for c in columns if c not in ("mountain_name", "forecast_time")]
                execute_values(cur, f"""
                    INSERT INTO raw.weather_forecast ({", ".join(columns)})
                    VALUES %s
                    ON CONFLICT (mountain_name, forecast_time) DO UPDATE SET
                        {", ".join(f"{c} = EXCLUDED.{c}" for c in update_cols)}
                """, values)
        return len(values)
    finally:
        conn.close()


def get_tomorrow_summary(mountain_names: list[str]) -> list[dict]:
    """
    明日の天気サマリーを山ごとに返す。

    前日に翌日のコンディションを確認して登山の可否を判断するためのもの。

    返却キー:
        mountain_name, temp_min, temp_max, windspeed_max,
        precip_prob_max, snowfall_total
    """
    sql = """
        SELECT
            mountain_name,
            ROUND(MIN(temperature_2m)::numeric, 1)           AS temp_min,
            ROUND(MAX(temperature_2m)::numeric, 1)           AS temp_max,
            ROUND(MAX(windspeed_10m)::numeric, 1)            AS windspeed_max,
            ROUND(MAX(precipitation_probability)::numeric)   AS precip_prob_max,
            ROUND(SUM(snowfall)::numeric, 1)                 AS snowfall_total
        FROM raw.weather_forecast
        WHERE mountain_name = ANY(%(names)s)
          AND DATE(forecast_time AT TIME ZONE 'Asia/Tokyo') = (CURRENT_DATE + INTERVAL '1 day')
        GROUP BY mountain_name
        ORDER BY mountain_name
    """
    conn = _get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, {"names": mountain_names})
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]
    finally:
        conn.close()


def get_weather_data(
    mountain_names: list[str],
    granularity_hours: int = 1,
    past_days: int = 3,
    future_days: int = 7,
) -> pd.DataFrame:
    """
    指定した山の天気データを取得してDataFrameで返す。

    granularity_hoursで時間粒度を指定（1/3/6/12）。
    to_timestamp + floor(epoch / bucket_sec) でN時間バケットに集約する。

    風向の集計について:
      風向は0-360°の循環変数なので単純な AVG は不正確（例: 350°と10°の平均は0°
      だが算術平均だると180°になる）。
      正しい循環平均は atan2(mean(sin(θ)), mean(cos(θ))) で求める。

    返却カラム:
        mountain_name, time_bucket,
        temperature_2m(avg), temp_min, temp_max,
        snowfall(sum), windspeed_10m(max), winddirection_10m(circular_avg),
        precipitation_probability(avg),
        cloudcover_low/mid/high(avg)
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
            MAX(windspeed_10m)   AS windspeed_10m,
            -- 循環平均: atan2(sin平均, cos平均) → 0-360に正規化
            MOD(
                CAST(
                    degrees(atan2(
                        AVG(sin(radians(winddirection_10m::float))),
                        AVG(cos(radians(winddirection_10m::float)))
                    )) + 360
                AS numeric),
                360
            ) AS winddirection_10m,
            -- 降水確率: バケット内の平均（予報データにのみ存在）
            AVG(precipitation_probability)  AS precipitation_probability,
            -- 雲量: 低・中・高層それぞれの平均(0-100)
            AVG(cloudcover_low)   AS cloudcover_low,
            AVG(cloudcover_mid)   AS cloudcover_mid,
            AVG(cloudcover_high)  AS cloudcover_high
        FROM raw.weather_forecast
        WHERE mountain_name = ANY(%(names)s)
          AND forecast_time BETWEEN NOW() - %(past_days)s * INTERVAL '1 day'
                                AND NOW() + %(future_days)s * INTERVAL '1 day'
        GROUP BY mountain_name, time_bucket
        ORDER BY mountain_name, time_bucket
    """
    conn = _get_connection()
    try:
        return pd.read_sql(sql, conn, params={
            "bucket_sec":  bucket_sec,
            "names":       mountain_names,
            "past_days":   past_days,
            "future_days": future_days,
        })
    finally:
        conn.close()
