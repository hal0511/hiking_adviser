# =============================================================================
# tests/conftest.py
# pytest が自動で読み込む共通設定。fixture を複数のテストファイルで共有できる。
# =============================================================================

import psycopg2
import pytest

from loader.postgres import _get_connection, setup_schema


@pytest.fixture(scope='session')
def db_ready():
    """
    DBに繋がるか確認し、繋がればスキーマを作っておく (テスト全体で1回だけ)
    繋がらなければ DB を使うテストは skip する (fetcher のテストだけは DB なしで回せる)
    """
    try:
        _get_connection().close()
    except (psycopg2.OperationalError, KeyError) as e:
        pytest.skip(f'DB に接続できないので skip: {e}')
    setup_schema()


@pytest.fixture
def conn(db_ready):
    """
    テストごとのコネクション。最後に必ず rollback するので、テストデータは DB に残らない
    """
    conn = _get_connection()
    try:
        yield conn
    finally:
        conn.rollback()
        conn.close()
