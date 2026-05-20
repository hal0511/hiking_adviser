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

                # -------------------------------------------------------
                # 山マスターテーブル
                # ユーザーが追加した山をここで管理する。
                # アプリをシャットダウンしてもDBボリュームに永続化される。
                # -------------------------------------------------------
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS raw.mountains (
                        id         SERIAL PRIMARY KEY,
                        name       TEXT    NOT NULL UNIQUE,
                        latitude   NUMERIC NOT NULL,
                        longitude  NUMERIC NOT NULL,
                        elevation  INTEGER NOT NULL,
                        created_at TIMESTAMP NOT NULL DEFAULT NOW()
                    );
                """)

                # -------------------------------------------------------
                # 天気データテーブルの作成
                # mountain_name + forecast_time の組み合わせをユニークキーにする。
                # 理由: 同じ山・同じ時刻のデータを重複して入れないため。
                # ON CONFLICT DO NOTHING: 既存レコードはスキップ（upsertの一形態）。
                # -------------------------------------------------------
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS raw.weather_forecast (
                        id                SERIAL PRIMARY KEY,
                        mountain_name     TEXT        NOT NULL,
                        latitude          NUMERIC     NOT NULL,
                        longitude         NUMERIC     NOT NULL,
                        elevation         INTEGER,
                        forecast_time     TIMESTAMP   NOT NULL,
                        temperature_2m    NUMERIC,
                        precipitation     NUMERIC,
                        snowfall          NUMERIC,
                        snow_depth        NUMERIC,
                        windspeed_10m     NUMERIC,
                        winddirection_10m NUMERIC,
                        weathercode       INTEGER,
                        fetched_at        TIMESTAMP   NOT NULL,
                        UNIQUE (mountain_name, forecast_time)
                    );
                """)

                # -------------------------------------------------------
                # 既存テーブルへのカラム追加（冪等）
                # CREATE TABLE IF NOT EXISTS は既存テーブルに新カラムを追加しない。
                # ALTER TABLE ... ADD COLUMN IF NOT EXISTS で後から追加する。
                # これにより既存DBを壊さずにスキーマを進化させられる。
                # -------------------------------------------------------
                cur.execute("""
                    ALTER TABLE raw.weather_forecast
                    ADD COLUMN IF NOT EXISTS winddirection_10m        NUMERIC;
                """)
                cur.execute("""
                    ALTER TABLE raw.weather_forecast
                    ADD COLUMN IF NOT EXISTS precipitation_probability NUMERIC;
                """)
                cur.execute("""
                    ALTER TABLE raw.weather_forecast
                    ADD COLUMN IF NOT EXISTS cloudcover_low            NUMERIC;
                """)
                cur.execute("""
                    ALTER TABLE raw.weather_forecast
                    ADD COLUMN IF NOT EXISTS cloudcover_mid            NUMERIC;
                """)
                cur.execute("""
                    ALTER TABLE raw.weather_forecast
                    ADD COLUMN IF NOT EXISTS cloudcover_high           NUMERIC;
                """)

                logger.info("schema setup complete")

    finally:
        conn.close()


def upsert_mountains(mountains: list[dict]) -> None:
    """
    山マスターにデータを投入する（INSERT OR UPDATE）。

    ON CONFLICT ... DO UPDATE により:
    - 初回実行時: 全山を INSERT
    - 2回目以降: 座標・標高が変わっていれば UPDATE、同じなら実質スキップ

    Args:
        mountains: 山のリスト。各要素は name, lat, lon, elevation を持つdict。
    """
    if not mountains:
        return

    conn = _get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                values = [
                    (m["name"], m["lat"], m["lon"], m["elevation"])
                    for m in mountains
                ]
                execute_values(cur, """
                    INSERT INTO raw.mountains (name, latitude, longitude, elevation)
                    VALUES %s
                    ON CONFLICT (name) DO UPDATE SET
                        latitude  = EXCLUDED.latitude,
                        longitude = EXCLUDED.longitude,
                        elevation = EXCLUDED.elevation
                """, values)
                logger.info("upserted %d mountains", len(values))
    finally:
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
                    "precipitation_probability",
                    "snowfall", "snow_depth", "windspeed_10m",
                    "winddirection_10m", "weathercode",
                    "cloudcover_low", "cloudcover_mid", "cloudcover_high",
                    "fetched_at",
                ]

                values = [
                    tuple(record[col] for col in columns)
                    for record in records
                ]

                # ON CONFLICT DO UPDATE: 既存レコードも最新の予報値で上書きする。
                # DO NOTHING だと再取得しても新カラムが NULL のままになるため。
                # 天気予報は時間経過で更新されるので上書きが正しい挙動。
                update_cols = [c for c in columns if c not in ("mountain_name", "forecast_time")]
                sql = f"""
                    INSERT INTO raw.weather_forecast ({", ".join(columns)})
                    VALUES %s
                    ON CONFLICT (mountain_name, forecast_time) DO UPDATE SET
                        {", ".join(f"{c} = EXCLUDED.{c}" for c in update_cols)}
                """

                execute_values(cur, sql, values)
                logger.info("upserted %d records", len(values))

    finally:
        conn.close()
