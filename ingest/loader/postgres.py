# =============================================================================
# ingest/loader/postgres.py
# PostgreSQLへのデータ投入責務のみを持つモジュール。
#
# 設計方針:
#   - DBの接続情報は環境変数から取得する（コードにハードコードしない）
#   - スキーマ・テーブルの作成は冪等に行う（何度実行しても壊れない）
#   - raw層はデータを加工せずそのまま入れる（変換はdbtに任せる）
# =============================================================================

import logging
import os

import psycopg2
from psycopg2.extras import execute_values

logger = logging.getLogger(__name__)


def _get_connection():
    """
    環境変数からDB接続情報を取得してコネクションを返す。

    環境変数を使う理由:
      - パスワードをコードにハードコードすると、Gitに上げたときに漏洩する
      - 環境（開発/本番）ごとに接続先を変えやすい
      - docker-compose.ymlのenvironmentセクションで渡している
    """
    return psycopg2.connect(
        host=os.environ["DB_HOST"],
        port=os.environ.get("DB_PORT", "5432"),
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        dbname=os.environ["DB_NAME"],
    )


def setup_schema() -> None:
    """
    rawスキーマとテーブルを作成する。
    IF NOT EXISTS により冪等（何度実行しても同じ結果になる）。

    3層アーキテクチャ:
      raw  : 取得データをそのまま入れる層（ingestが担当）
      stg  : rawを軽くクレンジングした層（dbtが担当）
      out  : 分析・可視化用の最終層（dbtが担当）
    """
    conn = _get_connection()
    try:
        with conn:  # withブロックを抜けると自動でcommit（例外時はrollback）
            with conn.cursor() as cur:

                # rawスキーマの作成
                cur.execute("CREATE SCHEMA IF NOT EXISTS raw;")

                # 天気データテーブルの作成
                # mountain_name + forecast_time の組み合わせをユニークキーにする。
                # 理由: 同じ山・同じ時刻のデータを重複して入れないため。
                # ON CONFLICT DO NOTHING: 既存レコードはスキップ（upsertの一形態）。
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS raw.weather_forecast (
                        id              SERIAL PRIMARY KEY,
                        mountain_name   TEXT        NOT NULL,
                        latitude        NUMERIC     NOT NULL,
                        longitude       NUMERIC     NOT NULL,
                        elevation       INTEGER,
                        forecast_time   TIMESTAMP   NOT NULL,
                        temperature_2m  NUMERIC,
                        precipitation   NUMERIC,
                        snowfall        NUMERIC,
                        snow_depth      NUMERIC,
                        windspeed_10m   NUMERIC,
                        weathercode     INTEGER,
                        fetched_at      TIMESTAMP   NOT NULL,
                        UNIQUE (mountain_name, forecast_time)
                    );
                """)

                logger.info("schema setup complete")

    finally:
        # 必ずコネクションを閉じる。
        # 閉じないとコネクションが枯渇する（コネクションプールの概念）。
        conn.close()


def load_to_db(records: list[dict]) -> None:
    """
    レコードのリストをraw.weather_forecastテーブルに投入する。

    execute_values を使う理由:
      forループで1件ずつINSERTするよりはるかに速い。
      1000件を1回のSQL文でまとめてINSERTできる（バルクインサート）。
    """
    if not records:
        logger.warning("no records to load, skipping")
        return

    conn = _get_connection()
    try:
        with conn:
            with conn.cursor() as cur:

                # INSERTするカラムの順番を定義
                columns = [
                    "mountain_name", "latitude", "longitude", "elevation",
                    "forecast_time", "temperature_2m", "precipitation",
                    "snowfall", "snow_depth", "windspeed_10m",
                    "weathercode", "fetched_at",
                ]

                # dictのリストをtupleのリストに変換（execute_valuesの形式に合わせる）
                values = [
                    tuple(record[col] for col in columns)
                    for record in records
                ]

                sql = f"""
                    INSERT INTO raw.weather_forecast ({", ".join(columns)})
                    VALUES %s
                    ON CONFLICT (mountain_name, forecast_time) DO NOTHING
                """

                # execute_values: バルクインサートのためのpsycopg2ユーティリティ
                execute_values(cur, sql, values)

                logger.info("inserted %d records (duplicates skipped)", len(values))

    finally:
        conn.close()