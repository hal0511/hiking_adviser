# =============================================================================
# ingest/main.py
# エントリーポイント。fetcher -> loader のオーケストレーション。
#
# 設計方針:
#   main.py は「何をするか」だけを書く。「どうやるか」は fetcher/loader に任せる。
#   これにより、データソースが増えても main.py をほとんど変えずに済む。
# =============================================================================

import logging
import sys
import time
from contextlib import contextmanager

from fetcher.weather import fetch_weather
from loader.postgres import (
    get_current_mountains,
    load_to_db,
    setup_schema,
    sync_mountains,
)

# ===== 設定 =====

# print ではなく logging を使う理由:
#   - ログレベル(INFO/WARNING/ERROR)で重要度を分けられる
#   - タイムスタンプが自動でつく
#   - 本番ではファイル出力や Cloud Logging に切り替えやすい
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s - %(message)s',
)
logger = logging.getLogger(__name__)

# 初期シードデータ。DBに山が何も無いと困るので入れておく
# ユーザーがダッシュボードから追加した山は raw.mountains に残り、ここでは消さない
DEFAULT_MOUNTAINS = [
    {'name': '赤岳',   'latitude': 35.9697, 'longitude': 138.3706, 'elevation': 2899},
    {'name': '硫黄岳', 'latitude': 35.9811, 'longitude': 138.3703, 'elevation': 2760},
    {'name': '天狗岳', 'latitude': 36.0069, 'longitude': 138.3572, 'elevation': 2646},
    {'name': '蓼科山', 'latitude': 36.1053, 'longitude': 138.3008, 'elevation': 2531},
    {'name': '編笠山', 'latitude': 35.9303, 'longitude': 138.3608, 'elevation': 2524},
]


@contextmanager
def log_step(step_num: int, total_steps: int, name: str):
    """各ステップの開始・終了と経過時間をログに残す"""
    logger.info('[%d/%d] %s: start', step_num, total_steps, name)
    t0 = time.monotonic()  # 経過時間を測るためのクロック (時刻の巻き戻りの影響を受けない)
    yield
    logger.info('[%d/%d] %s: done (%.2fs)',
                step_num, total_steps, name, time.monotonic() - t0)


# ===== main =====

def main(mountains: list[dict] | None = None) -> None:
    logger.info('===== ingest pipeline start =====')

    if mountains is None:
        mountains = DEFAULT_MOUNTAINS

    with log_step(1, 4, 'setup_schema'):
        setup_schema()

    with log_step(2, 4, 'sync_mountains'):
        sync_mountains(mountains)

    # ダッシュボードから追加された山も含めて取るので、定数ではなくDBから読む
    with log_step(3, 4, 'fetch_weather'):
        target_mountains = [
            {'name': name, 'latitude': lat, 'longitude': lon, 'elevation': el}
            for name, (lat, lon, el) in get_current_mountains().items()
        ]
        records = fetch_weather(target_mountains)
        logger.info('fetched %d weather records', len(records))

    with log_step(4, 4, 'load_weather'):
        load_to_db('weather_forecast', records)

    logger.info('===== ingest pipeline complete =====')


if __name__ == '__main__':
    try:
        main()
    except Exception:
        # 終了コード1で落とす。compose の transform は
        # ingest の service_completed_successfully を待っているので、失敗を伝える必要がある
        logger.exception('pipeline failed')
        sys.exit(1)
