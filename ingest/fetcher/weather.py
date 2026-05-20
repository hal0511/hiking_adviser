# =============================================================================
# ingest/fetcher/weather.py
# 天気データの取得責務のみを持つモジュール。
#
# 使用API: Open-Meteo (https://open-meteo.com/)
#   - APIキー不要
#   - 無料
#   - 緯度経度を渡すだけで天気予報・過去データが取れる
#   - 雪崩リスク分析に必要な気温・降水量・風速・積雪量が取れる
# =============================================================================

import logging
from datetime import datetime, timezone

import requests

logger = logging.getLogger(__name__)

# Open-MeteoのAPIエンドポイント
# forecast: 天気予報（デフォルトで7日先まで）
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


def fetch_weather(mountains: list[dict]) -> list[dict]:
    """
    複数の山の天気データを取得してレコードのリストで返す。

    Args:
        mountains: 山のリスト。各要素は name, lat, lon, elevation を持つdict。

    Returns:
        DBに投入するレコードのリスト。
    """
    all_records = []

    for mountain in mountains:
        logger.info("fetching weather for: %s", mountain["name"])
        try:
            records = _fetch_single(mountain)
            all_records.extend(records)
        except Exception as e:
            # 1つの山でエラーが出ても他の山の処理を止めない。
            # 本番パイプラインでは部分失敗のハンドリングが重要。
            logger.warning("failed to fetch %s: %s", mountain["name"], e)

    return all_records


def _fetch_single(mountain: dict) -> list[dict]:
    """
    1つの山の天気データを取得する。
    アンダースコア始まり(_)はモジュール内部で使う関数の慣習。
    外部からは fetch_weather() だけを使う。
    """
    params = {
        "latitude": mountain["lat"],
        "longitude": mountain["lon"],
        "elevation": mountain["elevation"],

        # hourly: 1時間ごとのデータ項目を指定する。
        # 雪崩リスク分析に必要な項目を取得:
        #   temperature_2m       : 地上2mの気温(℃)
        #   precipitation        : 降水量(mm)
        #   snowfall             : 降雪量(cm)
        #   snow_depth           : 積雪深(m)
        #   windspeed_10m        : 地上10mの風速(m/s)
        #   winddirection_10m    : 地上10mの風向(気象学的、0=北から、時計回り)
        #   weathercode          : 天気コード(WMO標準)
        "hourly": "temperature_2m,precipitation,precipitation_probability,snowfall,snow_depth,windspeed_10m,winddirection_10m,weathercode,cloudcover_low,cloudcover_mid,cloudcover_high",

        # 風速単位
        "wind_speed_unit": "ms",

        # タイムゾーンをAsia/Tokyoにすると時刻がJSTで返ってくる。
        "timezone": "Asia/Tokyo",

        # past_days: 過去何日分のデータを含めるか。
        # 数日前からの気温推移を雪崩リスク判定に使うため取得する。
        "past_days": 3,

        # forecast_days: 予報を何日先まで取得するか。
        "forecast_days": 7,
    }

    # タイムアウトは必ず設定する。
    # 設定しないと外部APIが応答しない場合にプロセスが永遠に待つ。
    response = requests.get(OPEN_METEO_URL, params=params, timeout=30)

    # ステータスコードが4xx/5xxの場合に例外を発生させる。
    # これがないと失敗しても気づかない。
    response.raise_for_status()

    data = response.json()

    # APIレスポンスを1時間1レコードのフラットな構造に変換する。
    # 理由: DBのテーブル設計を「1行1時刻」にするため。
    return _parse_hourly(mountain, data)


def _parse_hourly(mountain: dict, data: dict) -> list[dict]:
    """
    Open-MeteoのレスポンスをDBに入れやすいフラットな形に変換する。

    Open-MeteoはAPIレスポンスの形式として、
    各項目が時刻の配列になっている。例:
    {
        "hourly": {
            "time":               ["2024-01-01T00:00", "2024-01-01T01:00", ...],
            "temperature_2m":     [-5.2, -5.8, ...],
            "winddirection_10m":  [270, 285, ...],  # 度(°)、北=0、時計回り
            ...
        }
    }

    これを1時刻1レコードのリストに変換する。
    """
    hourly = data["hourly"]
    times = hourly["time"]

    # fetchした時刻をDBに記録しておく（データの鮮度管理のため）。
    fetched_at = datetime.now(timezone.utc).isoformat()

    records = []
    for i, time_str in enumerate(times):
        record = {
            "mountain_name":      mountain["name"],
            "latitude":           mountain["lat"],
            "longitude":          mountain["lon"],
            "elevation":          mountain["elevation"],
            "forecast_time":      time_str,
            "temperature_2m":           hourly["temperature_2m"][i],
            "precipitation":            hourly["precipitation"][i],
            "precipitation_probability": hourly["precipitation_probability"][i],
            "snowfall":                 hourly["snowfall"][i],
            "snow_depth":               hourly["snow_depth"][i],
            "windspeed_10m":            hourly["windspeed_10m"][i],
            "winddirection_10m":        hourly["winddirection_10m"][i],
            "weathercode":              hourly["weathercode"][i],
            "cloudcover_low":           hourly["cloudcover_low"][i],
            "cloudcover_mid":           hourly["cloudcover_mid"][i],
            "cloudcover_high":          hourly["cloudcover_high"][i],
            "fetched_at":               fetched_at,
        }
        records.append(record)

    return records
