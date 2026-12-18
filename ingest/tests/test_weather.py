import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import requests

from fetcher.weather import (
    HOURLY_DATA,
    _fetch_single,
    _parse_hourly,
    fetch_weather,
)


@pytest.fixture
def mountain():
    return {'name': '赤岳', 'latitude': 35.97, 'longitude': 138.37, 'elevation': 2899}


@pytest.fixture
def mountains():
    return [
        {'name': '赤岳', 'latitude': 35.97, 'longitude': 138.37, 'elevation': 2899},
        {'name': '硫黄岳', 'latitude': 35.98, 'longitude': 138.37, 'elevation': 2760},
    ]


# 実際のAPIレスポンスを保存してある (-1~+1日分の1時間ごとデータ)
def sample_api_response() -> dict:
    path = Path(__file__).parent / 'fixtures' / 'open_meteo_sample_response.json'
    return json.loads(path.read_text())


def test_parse_hourly_convert_to_flat_records(mountain):
    """
        テストしたい項目
        1. 件数が合っているか
        2. キーがそろっているか
        3. 値が正しいインデックスと対応しているか
        4. 固定の値が全レコードで一致しているか
    """
    data = sample_api_response()

    parsed_records = _parse_hourly(mountain=mountain, data=data)

    # 1. 件数が合っているか -> 1時点1レコードにしているので元の時点数と同じになればok
    assert len(parsed_records) == len(data['hourly']['time'])

    # 2. キーが揃っているか
    expected_keys = {
        'mountain_name', 'latitude', 'longitude', 'elevation',
        'forecast_time',
        *HOURLY_DATA,
        'fetched_at',
    }
    assert set(parsed_records[0].keys()) == expected_keys

    # 3. 値が正しいインデックスと対応しているか
    assert parsed_records[0]['temperature_2m'] == data['hourly']['temperature_2m'][0]
    assert parsed_records[1]['temperature_2m'] == data['hourly']['temperature_2m'][1]
    assert parsed_records[0]['forecast_time'] == data['hourly']['time'][0]
    assert parsed_records[1]['forecast_time'] == data['hourly']['time'][1]

    # 4. 固定の値が全レコードで一致しているか。fetched_at は変わるので型チェック
    assert all(r['mountain_name'] == '赤岳' for r in parsed_records)
    assert all(r['latitude'] == 35.97 for r in parsed_records)
    assert all(r['longitude'] == 138.37 for r in parsed_records)
    assert all(r['elevation'] == 2899 for r in parsed_records)
    assert isinstance(parsed_records[0]['fetched_at'], str)


def test_parse_hourly_allows_null_values(mountain):
    """
        テストしたい項目
        1. Open-Meteo が null を返した項目があってもレコードは捨てずに None で残す
    """
    data = sample_api_response()
    data['hourly']['precipitation_probability'][0] = None

    parsed_records = _parse_hourly(mountain=mountain, data=data)

    assert len(parsed_records) == len(data['hourly']['time'])
    assert parsed_records[0]['precipitation_probability'] is None


def test_parse_hourly_skips_invalid_record(mountain, caplog):
    """
        テストしたい項目
        1. 型がおかしいレコードだけスキップされるか
        2. ログに記録されるか
    """
    data = sample_api_response()
    data['hourly']['temperature_2m'][0] = 'abc'  # strict なので文字列は弾かれる

    parsed_records = _parse_hourly(mountain=mountain, data=data)

    assert len(parsed_records) == len(data['hourly']['time']) - 1
    assert 'Skip invalid record for 赤岳' in caplog.text


def test_fetch_single_sends_correct_params(mountain):
    """
        テストしたい項目
        1. 渡したいパラメーターが揃っているか
        2. パラメーターの値が入れ替わっていないか
        3. timeoutが設定されているか
    """
    fake_response = MagicMock()
    fake_response.json.return_value = sample_api_response()

    # この中は requests.get が fake_response を返すものに入れ替わる
    with patch('fetcher.weather.requests.get', return_value=fake_response) as mock_get:
        _fetch_single(mountain=mountain)

    # MagicMock は何を渡して呼ばれたかを確認できる
    assert mock_get.call_args.kwargs['timeout'] == 30

    params = mock_get.call_args.kwargs['params']
    assert params['latitude'] == 35.97
    assert params['longitude'] == 138.37
    assert params['elevation'] == 2899
    assert params['hourly'] == ','.join(HOURLY_DATA)

    expected_params = {
        'latitude', 'longitude', 'elevation', 'hourly',
        'timezone', 'wind_speed_unit', 'past_days', 'forecast_days',
    }
    assert set(params.keys()) == expected_params

    assert mock_get.call_args.args[0] == 'https://api.open-meteo.com/v1/forecast'


def test_fetch_single_propagates_http_error(mountain):
    """
        テストしたい項目
        1. 例外を握りつぶさないか (伝播させられるか)
    """
    fake_response = MagicMock()
    fake_response.raise_for_status.side_effect = requests.HTTPError('500 error')

    with patch('fetcher.weather.requests.get', return_value=fake_response):
        # 「この中で requests.HTTPError を期待するよ」の意味
        # 例外が起こらずに with ブロックを抜けたらテスト失敗
        with pytest.raises(requests.HTTPError):
            _fetch_single(mountain=mountain)


def test_fetch_weather_continues_on_partial_failure(caplog, mountains):
    """
        テストしたい項目
        1. 一座こけても他は走るか
        2. loggerにエラーが記録されるか
    """

    # 赤岳で失敗させる関数。return の中身は適当でok
    def fake_fetch_single(mountain):
        if mountain['name'] == '赤岳':
            raise requests.HTTPError('500 error')
        return [{'mountain_name': mountain['name'], 'temperature_2m': 10.0}]

    with patch('fetcher.weather._fetch_single', side_effect=fake_fetch_single):
        records = fetch_weather(mountains)

    assert len(records) == 1
    assert records[0]['mountain_name'] == '硫黄岳'
    assert 'Fetch failed for 赤岳' in caplog.text
