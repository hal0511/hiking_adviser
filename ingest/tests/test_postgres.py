import logging
from pathlib import Path
from unittest.mock import patch

import pytest

from loader.postgres import (
    _load_sql,
    get_current_mountains,
    load_to_db,
    sync_mountains,
)

# 本物の DB を使うテスト。conftest.py の conn fixture が最後に rollback するので DB は汚れない
# DB に繋がらない環境では skip される


@pytest.fixture
def records_mountains():
    return [{'name': 'テスト岳', 'latitude': 1.0, 'longitude': 2.0, 'elevation': 100}]


@pytest.fixture
def records_weather_forecast():
    return [{
        'mountain_name': 'テスト岳',
        'latitude': 1.0,
        'longitude': 2.0,
        'elevation': 100,
        'forecast_time': '1996-05-11T00:00',
        # ----- HOURLY_DATA -----
        'temperature_2m': -1.0,
        'precipitation': 0.0,
        'precipitation_probability': None,
        'snowfall': 0.0,
        'snow_depth': 0.5,
        'windspeed_10m': 20.0,
        'winddirection_10m': 270.0,
        'weathercode': 5,
        'cloudcover_low': 10.0,
        'cloudcover_mid': 20.0,
        'cloudcover_high': 30.0,
        'fetched_at': '1996-05-11T00:00:00+00:00',
    }]


# ===== DB不要 =====

def test_load_sql():
    """
        テストしたい項目
        1. コメントアウトが消されているか
        2. sqlが返ってくるか
    """
    fake_sql_dir = Path(__file__).resolve().parent / 'fixtures'
    sql_str = _load_sql('sample_sql', sql_dir=fake_sql_dir)

    # 頭と途中に入っているコメントアウトが消されていればok
    assert sql_str == 'SELECT 1;'


def test_load_to_db_raises_on_invalid_table():
    """
        テストしたい項目
        1. 設定外のテーブル名がきた時に ValueError が上がるか
    """
    with pytest.raises(ValueError):
        load_to_db('fake_table_name', [{'hoge': 'hogehoge'}])


def test_load_to_db_skips_when_no_records(caplog):
    """
        テストしたい項目
        1. 空のレコードは登録しない (コネクションも作らない)
        2. ログにそれが記録される
    """
    with patch('loader.postgres._get_connection') as mock_get_conn:
        load_to_db('mountains', [])

    mock_get_conn.assert_not_called()
    assert 'No records to load' in caplog.text


# ===== DBを使う =====

def test_load_to_db_upsert_mountains(conn, records_mountains):
    """
        テストしたい項目
        1. raw.mountains への upsert が機能するか
    """
    load_to_db('mountains', records_mountains, conn)

    with conn.cursor() as cur:
        # execute の第二引数はタプル。1つだけの時は (x,) と書く
        cur.execute('SELECT name, latitude FROM raw.mountains WHERE name = %s', ('テスト岳',))
        assert cur.fetchone() == ('テスト岳', 1.0)


def test_load_to_db_upsert_weather_forecast(conn, records_weather_forecast):
    """
        テストしたい項目
        1. raw.weather_forecast への insert が機能するか
        2. 同じ (mountain_name, forecast_time) は上書きされるか
    """
    load_to_db('weather_forecast', records_weather_forecast, conn)

    updated = [{**records_weather_forecast[0], 'temperature_2m': -5.0}]
    load_to_db('weather_forecast', updated, conn)

    with conn.cursor() as cur:
        cur.execute(
            'SELECT COUNT(*), MAX(temperature_2m) FROM raw.weather_forecast WHERE mountain_name = %s',
            ('テスト岳',))
        assert cur.fetchone() == (1, -5.0)


def test_get_current_mountains_returns_latest(conn):
    """
        テストしたい項目
        1. 同じ山を2回入れたら、後から入れた値になっているか
    """
    load_to_db('mountains', [{'name': 'テスト山', 'latitude': 1.0, 'longitude': 1.0, 'elevation': 100}], conn)
    load_to_db('mountains', [{'name': 'テスト山', 'latitude': 2.0, 'longitude': 2.0, 'elevation': 200}], conn)

    current = get_current_mountains(conn)
    assert current['テスト山'] == (2.0, 2.0, 200)


def test_sync_mountains_skips_when_unchanged(conn, caplog):
    """
        テストしたい項目
        1. 入っている情報と違いがなければ upsert は発生しない
        2. 書いたログメッセージが残っている
    """
    m = {'name': 'テスト山', 'latitude': 1.0, 'longitude': 1.0, 'elevation': 100}
    load_to_db('mountains', [m], conn)

    # info のログを拾うためにログレベルをここだけ下げる
    with caplog.at_level(logging.INFO, logger='loader.postgres'):
        with patch('loader.postgres.load_to_db') as mock_load:
            sync_mountains(mountains=[m], conn=conn)

    mock_load.assert_not_called()
    assert 'No change for テスト山' in caplog.text


def test_sync_mountains_updates_when_changed(conn):
    """
        テストしたい項目
        1. 山の情報が変わったら更新してくれるか (変化を検知できるか)
        2. 行は増えない (name UNIQUE で upsert)
    """
    load_to_db('mountains', [{'name': 'テスト山', 'latitude': 1.0, 'longitude': 1.0, 'elevation': 100}], conn)
    sync_mountains([{'name': 'テスト山', 'latitude': 2.0, 'longitude': 2.0, 'elevation': 200}], conn)

    assert get_current_mountains(conn)['テスト山'] == (2.0, 2.0, 200)
    with conn.cursor() as cur:
        cur.execute('SELECT COUNT(*) FROM raw.mountains WHERE name = %s', ('テスト山',))
        assert cur.fetchone()[0] == 1
