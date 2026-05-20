# =============================================================================
# ingest/main.py
# エントリーポイント。指揮者の役割。
#
# 設計方針:
#   main.pyは「何をするか」だけを書く。
#   「どうやるか」はfetcher/loader に委譲する。
#   これにより、データソースが増えてもmain.pyを変えずに済む。
# =============================================================================

import logging
import sys

from fetcher.weather import fetch_weather
from loader.postgres import load_to_db, setup_schema, upsert_mountains

# -----------------------------------------------------------------------------
# ロギング設定
# printではなくloggingを使う理由:
#   - ログレベル(INFO/WARNING/ERROR)で重要度を分けられる
#   - タイムスタンプが自動でつく
#   - 本番ではファイル出力やCloudLoggingに切り替えやすい
# -----------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)
logger = logging.getLogger(__name__)

# -----------------------------------------------------------------------------
# デフォルト山リスト（初期シードデータ）
#
# ユーザーがダッシュボードから追加した山はDBに永続化される。
# このリストはDBが空のとき（初回起動時）に投入するデフォルトセット。
# 2回目以降の起動では upsert なのでデータが重複することはない。
# -----------------------------------------------------------------------------
DEFAULT_MOUNTAINS = [
    {"name": "赤岳",   "lat": 35.9697, "lon": 138.3706, "elevation": 2899},
    {"name": "硫黄岳", "lat": 35.9811, "lon": 138.3703, "elevation": 2760},
    {"name": "天狗岳", "lat": 36.0069, "lon": 138.3572, "elevation": 2646},
    {"name": "蓼科山", "lat": 36.1053, "lon": 138.3008, "elevation": 2531},
    {"name": "編笠山", "lat": 35.9303, "lon": 138.3608, "elevation": 2524},
]


def main() -> None:
    logger.info("=== ingest pipeline start ===")

    # Step 1: DBのスキーマ初期化
    # rawスキーマとテーブルが存在しない場合は作成する。
    # 冪等性(何度実行しても同じ結果になること)を意識した設計。
    logger.info("Step 1: setting up database schema")
    setup_schema()

    # Step 2: デフォルト山リストをDBに登録（初回のみ実質INSERT、以降はupsert）
    # ダッシュボードからユーザーが追加した山も raw.mountains に入っており、
    # ここでは上書きしない（upsert: 同名なら座標が変わった場合のみ更新）。
    logger.info("Step 2: upserting default mountains to raw.mountains")
    upsert_mountains(DEFAULT_MOUNTAINS)

    # Step 3: DBの山リストを読んで天気データを取得
    # ユーザーが追加した山も含めて全山の天気を取得するため、
    # 定数ではなくDBから読む。
    from loader.postgres import _get_connection
    conn = _get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT name, latitude::float, longitude::float, elevation FROM raw.mountains")
            mountains = [
                {"name": r[0], "lat": r[1], "lon": r[2], "elevation": r[3]}
                for r in cur.fetchall()
            ]
    finally:
        conn.close()

    logger.info("Step 3: fetching weather data for %d mountains", len(mountains))
    records = fetch_weather(mountains)
    logger.info("fetched %d records", len(records))

    # Step 4: DBへの投入
    logger.info("Step 4: loading records into raw schema")
    load_to_db(records)

    logger.info("=== ingest pipeline complete ===")


# -----------------------------------------------------------------------------
# if __name__ == "__main__": の意味:
#   このファイルが直接実行されたときだけmain()を呼ぶ。
#   別のファイルからimportされたときは実行しない。
#   Pythonのお作法として必ず書く。
# -----------------------------------------------------------------------------
if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        logger.error("pipeline failed: %s", e)
        sys.exit(1)
