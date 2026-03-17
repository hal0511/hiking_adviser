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
from loader.postgres import load_to_db, setup_schema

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
# 対象の山リスト
# 本来はGoogle Maps APIや別DBから取得するが、
# Phase1ではシンプルに定数として定義する。
# 緯度経度はOpen-MeteoのAPIに渡す。
# -----------------------------------------------------------------------------
MOUNTAINS = [
    {"name": "赤岳",       "lat": 35.9697, "lon": 138.3706, "elevation": 2899},
    {"name": "硫黄岳",     "lat": 35.9811, "lon": 138.3703, "elevation": 2760},
    {"name": "天狗岳",     "lat": 36.0069, "lon": 138.3572, "elevation": 2646},
    {"name": "蓼科山",     "lat": 36.1053, "lon": 138.3008, "elevation": 2531},
    {"name": "編笠山",     "lat": 35.9303, "lon": 138.3608, "elevation": 2524},
]


def main() -> None:
    logger.info("=== ingest pipeline start ===")

    # Step 1: DBのスキーマ初期化
    # rawスキーマとテーブルが存在しない場合は作成する。
    # 冪等性(何度実行しても同じ結果になること)を意識した設計。
    logger.info("Step 1: setting up database schema")
    setup_schema()

    # Step 2: 天気データの取得
    logger.info("Step 2: fetching weather data for %d mountains", len(MOUNTAINS))
    records = fetch_weather(MOUNTAINS)
    logger.info("fetched %d records", len(records))

    # Step 3: DBへの投入
    logger.info("Step 3: loading records into raw schema")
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