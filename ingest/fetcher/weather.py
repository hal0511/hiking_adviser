# =============================================================================
# ingest/fetcher/weather.py
# 天気データの取得責務のみを持つモジュール。
#
# 使用API: Open-Meteo (https://open-meteo.com/)
#   - APIキー不要・無料
#   - 緯度経度を渡すだけで天気予報・過去データが取れる
#   - 雪崩リスク分析に必要な気温・降水量・風速・積雪量が取れる
# =============================================================================

import logging
from datetime import datetime, timezone

import requests
from pydantic import BaseModel, ConfigDict, ValidationError

logger = logging.getLogger(__name__)

# ===== 基本設定 =====
# ここから天気は取ってくる (forecast: デフォルトで7日先まで)
OPEN_METEO_URL = 'https://api.open-meteo.com/v1/forecast'
TIMEOUT = 30  # 設定しないと外部APIが応答しない場合にプロセスが永遠に待つ

# 時間ごとに何のデータが欲しいか
# ここを足したら以下も忘れずに変える (HOURLY_DATA で検索すれば出てくる)
#   - WeatherRecord
#   - loader/postgres.py の TABLE_COLUMNS
#   - loader/sql/create_*.sql, migrate_*.sql, upsert_*.sql
HOURLY_DATA = [
    'temperature_2m',             # 地上2mの気温(℃)
    'precipitation',              # 降水量(mm)
    'precipitation_probability',  # 降水確率(%)
    'snowfall',                   # 降雪量(cm)
    'snow_depth',                 # 積雪深(m)
    'windspeed_10m',              # 地上10mの風速(m/s)
    'winddirection_10m',          # 地上10mの風向(°, 0=北から, 時計回り)
    'weathercode',                # 天気コード(WMO標準)
    'cloudcover_low',             # 下層雲量(%)
    'cloudcover_mid',             # 中層雲量(%)
    'cloudcover_high',            # 上層雲量(%)
]


# ===== スキーマ =====

# なんのカラムがあるか一覧できる場所 & 取ってくるデータの型チェック
# (TypedDict は静的な型ヒントだけで、実行時には何もチェックしてくれない)
class WeatherRecord(BaseModel):
    # strict: '1.0' のような文字列を勝手に数値に変換しない
    model_config = ConfigDict(strict=True)

    # ----- UKになる組み合わせ -----
    mountain_name: str
    forecast_time: str  # 予報時刻または過去時刻 (JST, ISO8601)

    # ----- 山ごとに固定 -----
    latitude: float
    longitude: float
    elevation: int

    # ----- HOURLY_DATA -----
    # Open-Meteo は値が無い時刻に null を返すことがある
    # (過去日の降水確率など) ので None も許容する
    temperature_2m: float | None
    precipitation: float | None
    precipitation_probability: float | None
    snowfall: float | None
    snow_depth: float | None
    windspeed_10m: float | None
    winddirection_10m: float | None
    weathercode: int | None
    cloudcover_low: float | None
    cloudcover_mid: float | None
    cloudcover_high: float | None

    # データの取得時刻 (UTC, ISO8601)。データの鮮度管理のため
    fetched_at: str


# ===== 関数 =====

# Open-Meteo はAPIレスポンスの形式として、各項目が時刻の配列になっている
#   {"hourly": {"time": ["2024-01-01T00:00", ...], "temperature_2m": [-5.2, ...], ...}}
# これをDBに入れやすい1時刻1レコードのリストにする。モックなしでテストできる純粋な関数
def _parse_hourly(
        mountain: dict,
        data: dict,
) -> list[dict]:
    """
    APIで取ってきたものをDBに入れやすい1時刻1レコードに変える

    Args:
        mountain: name(山の名前), latitude(緯度), longitude(経度), elevation(標高)
        data: Open-Meteo のレスポンス。時系列データは値がリストになっている
    """

    # データの取得時刻
    fetched_at = datetime.now(timezone.utc).isoformat()

    hourly = data['hourly']
    times = hourly['time']

    records = []
    for i, time_str in enumerate(times):
        record = {
            'mountain_name': mountain['name'],
            'latitude': mountain['latitude'],
            'longitude': mountain['longitude'],
            'elevation': mountain['elevation'],
            'forecast_time': time_str,
            # time_str ごとの天気情報 (HOURLY_DATA)
            **{key: hourly[key][i] for key in HOURLY_DATA},
            'fetched_at': fetched_at,
        }

        # データの型チェック。しくじったら不正値が発生したことと、その内容を記録してスキップ
        try:
            validated = WeatherRecord.model_validate(record)
        except ValidationError as e:
            logger.warning('Skip invalid record for %s at %s: %s',
                           mountain['name'], time_str, e)
            for err in e.errors():
                logger.warning('field=%s reason=%s value=%s',
                               err['loc'], err['msg'], err.get('input'))
            continue

        records.append(validated.model_dump())

    return records


# 一座ずつ取る関数と、それを繰り返す関数に分ける
# 一座ずつ取る方はエラーが発生したら raise する。繰り返す方でキャッチしてスキップする
def _fetch_single(
        mountain: dict,
) -> list[dict]:
    """
    天気データが欲しい山を渡して、1時刻1レコードの形で返してもらう
    アンダースコア始まり(_)はモジュール内部で使う関数の慣習。外部からは fetch_weather() を使う

    Args:
        mountain: {name(山の名前), latitude(緯度), longitude(経度), elevation(標高)}
    """

    params = {
        # 山の天気データに必須のもの
        'latitude': mountain['latitude'],
        'longitude': mountain['longitude'],
        'elevation': mountain['elevation'],

        # 時間ごとに欲しいデータ。カンマで繋げて一つにする
        'hourly': ','.join(HOURLY_DATA),

        # 欲しいデータの詳細設定
        'timezone': 'Asia/Tokyo',  # 時刻がJSTで返ってくる
        'wind_speed_unit': 'ms',   # 風速単位
        'past_days': 3,            # 何日前から欲しいか (数日前からの気温推移を雪崩リスク判定に使う)
        'forecast_days': 7,        # 何日先まで欲しいか
    }

    response = requests.get(OPEN_METEO_URL, params=params, timeout=TIMEOUT)

    # ステータスコード 4xx/5xx で例外発生。投げっぱなしでok, fetch_weather で回収する
    response.raise_for_status()

    return _parse_hourly(mountain=mountain, data=response.json())


def fetch_weather(
        mountains: list[dict],
) -> list[dict]:
    """
    複数の山の天気データを取得してレコードのリストで返す

    Args:
        mountains: 山ごとの辞書のリスト
            [{name, latitude, longitude, elevation}, ...]
    Returns:
        山ごとの1時刻1レコードをまとめたリスト
    """

    all_records = []

    for mountain in mountains:
        logger.info('Start fetching weather for: %s', mountain['name'])

        # 1つの山でエラーが出ても他の山の処理を止めない (部分失敗のハンドリング)
        try:
            records = _fetch_single(mountain=mountain)
            # 入れ子にせず伸ばしていく。フラットな方が扱いやすい
            all_records.extend(records)

        # raise_for_status で上がってくる 4xx/5xx 系エラー
        except requests.HTTPError as e:
            status = e.response.status_code if e.response is not None else None
            logger.error('Fetch failed for %s: status=%s, %s',
                         mountain['name'], status, e)

        # その他の requests のエラー (timeout, 接続エラーなど)
        except requests.RequestException as e:
            logger.error('Fetch failed for %s: %s', mountain['name'], e)

    return all_records
