# =============================================================================
# ingest/loader/postgres.py
# PostgreSQLへのデータ投入・読み取り責務のみを持つモジュール。
#
# 設計方針:
#   - DBの接続情報は環境変数から取得する（コードにハードコードしない）
#   - スキーマ・テーブルの作成は冪等に行う（何度実行しても壊れない）
#   - raw層はデータを加工せずそのまま入れる（変換はdbtに任せる）
#   - SQLは loader/sql/*.sql に分けて置く（Pythonの文字列に埋め込まない）
# =============================================================================

import logging
import os
import re
from pathlib import Path

import psycopg2
from dotenv import load_dotenv
from psycopg2.extras import execute_values

logger = logging.getLogger(__name__)

# ===== 設定 =====
# プロジェクトルートの .env を読む (ingest/loader/postgres.py から見て parents[2])
# compose で動かすときは environment で渡されるので .env が無くても問題ない
# (load_dotenv は既にある環境変数を上書きしない)
load_dotenv(Path(__file__).resolve().parents[2] / '.env')

SQL_DIR = Path(__file__).resolve().parent / 'sql'

# 書き込み対象のテーブルとカラムの順番
# upsert_raw_<table>.sql の INSERT 句と順番を合わせる
TABLE_COLUMNS = {
    'mountains': [
        'name', 'latitude', 'longitude', 'elevation',
    ],
    'weather_forecast': [
        'mountain_name', 'latitude', 'longitude', 'elevation',
        'forecast_time',
        # HOURLY_DATA
        'temperature_2m', 'precipitation', 'precipitation_probability',
        'snowfall', 'snow_depth',
        'windspeed_10m', 'winddirection_10m',
        'weathercode',
        'cloudcover_low', 'cloudcover_mid', 'cloudcover_high',
        'fetched_at',
    ],
}


# ===== 関数 =====

def _get_connection():
    """
    環境変数からDB接続情報を取得してコネクションを返す

    環境変数を使う理由:
      - パスワードをコードにハードコードすると、Gitに上げたときに漏洩する
      - 環境（ローカル/compose/本番）ごとに接続先を変えやすい
    """
    return psycopg2.connect(
        host=os.environ.get('DB_HOST', 'localhost'),  # ローカル実行なら localhost, compose なら db
        port=os.environ.get('DB_PORT', '5432'),
        user=os.environ['DB_USER'],          # デフォルト値なし。無ければ KeyError で気づける
        password=os.environ['DB_PASSWORD'],
        dbname=os.environ['DB_NAME'],
    )


def _load_sql(
        fname: str,
        sql_dir: Path = SQL_DIR,
) -> str:
    """
    sql/ にあるファイルを読んで、ブロックコメントを消して str にする

    Args:
        fname: sqlファイル名。親パス不要, 拡張子不要
    """
    raw_sql_str = (sql_dir / f'{fname}.sql').read_text()
    return re.sub(r'/\*.*?\*/', '', raw_sql_str, flags=re.DOTALL).strip()


def setup_schema() -> None:
    """
    rawスキーマとテーブルを作成する。IF NOT EXISTS により冪等

    3層アーキテクチャ:
      raw  : 取得データをそのまま入れる層（ingestが担当）
      stg  : rawを軽くクレンジングした層（dbtが担当）
      out  : 分析・可視化用の最終層（dbtが担当）
    """
    conn = _get_connection()
    try:
        # with conn: ブロックを抜けると commit（例外時は rollback）
        with conn:
            with conn.cursor() as cur:
                cur.execute('CREATE SCHEMA IF NOT EXISTS raw;')
                cur.execute(_load_sql('create_raw_mountains'))
                cur.execute(_load_sql('create_raw_weather_forecast'))
                # 古いDBボリュームにカラムを足す
                cur.execute(_load_sql('migrate_raw_weather_forecast'))
        logger.info('Schema setup complete.')
    finally:
        # こけてもコネクションは閉じる
        conn.close()


def load_to_db(table_name: str, records: list[dict], conn=None) -> None:
    """
    テーブルにデータを upsert する

    execute_values を使う理由:
      forループで1件ずつINSERTするよりはるかに速い（バルクインサート）

    Args:
        table_name: mountains | weather_forecast
        records: [{column_name: value, ...}, ...]
        conn: 引数として渡すと commit も close もしない（テストで rollback したいので）
    """
    # テーブル名が違うと入れられないので例外。呼ぶ側でキャッチしてもらう
    if table_name not in TABLE_COLUMNS:
        raise ValueError(
            f'Invalid table name: {table_name}. ({" | ".join(TABLE_COLUMNS)})')

    # レコードが無ければ飛ばす。処理は続けられるので warning でok
    if not records:
        logger.warning('No records to load, skipping.')
        return

    # 外から conn が渡されなかったら自分で作る
    use_owns_connection = conn is None
    if use_owns_connection:
        conn = _get_connection()

    try:
        # with conn: の自動 commit は使わない（外から渡された conn を rollback したいので）
        with conn.cursor() as cur:
            sql = _load_sql(f'upsert_raw_{table_name}')
            # 値をカラムの順番通りのタプルにする
            values = [
                tuple(record[col] for col in TABLE_COLUMNS[table_name])
                for record in records
            ]
            execute_values(cur, sql, values)
            logger.info('Upserted %d records into raw.%s.', len(values), table_name)

        if use_owns_connection:
            conn.commit()
    except Exception:
        if use_owns_connection:
            conn.rollback()
        raise
    finally:
        if use_owns_connection:
            conn.close()


def get_current_mountains(conn=None) -> dict[str, tuple]:
    """
    raw.mountains にある山の一覧を取得する（ダッシュボードから追加された山も含む）

    Args:
        conn: 引数として渡すと close しない
    Returns:
        {name: (latitude, longitude, elevation)}
    """
    use_owns_connection = conn is None
    if use_owns_connection:
        conn = _get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute(_load_sql('fetch_current_mountains'))
            rows = cur.fetchall()
        # NUMERIC は Decimal で返ってくるので float に揃える
        return {row[0]: (float(row[1]), float(row[2]), int(row[3])) for row in rows}
    finally:
        # 読み取りだけなので commit は不要。でもトランザクションは開いているので閉じる
        if use_owns_connection:
            conn.close()


def sync_mountains(mountains: list[dict], conn=None) -> None:
    """
    渡された山のうち、新しい山・座標や標高が変わった山だけを upsert する

    Args:
        mountains: [{name, latitude, longitude, elevation}, ...]
        conn: 引数として渡すと commit も close もしない
    """
    current = get_current_mountains(conn)

    to_upsert = []
    for mountain in mountains:
        latest = current.get(mountain['name'])
        new_values = (mountain['latitude'], mountain['longitude'], mountain['elevation'])

        # 未登録か、登録済みの値と違えば対象
        if latest is None or latest != new_values:
            to_upsert.append(mountain)
        else:
            logger.info('No change for %s, skip upsert', mountain['name'])

    if to_upsert:
        load_to_db('mountains', to_upsert, conn)
