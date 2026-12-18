# 勉強の記録

このアプリを教材にして、ingest / transform を自分で一から書き直しながら勉強した記録。
もともと `~/Documents/01_STUDY/hiking_adviser` で進めていたものをここに集約した（2026-12-18）。

| ファイル | 内容 |
|---|---|
| [build_order.md](build_order.md) | 作る順序（機能ごとに作って最後に compose する方針） |
| [ingest.md](ingest.md) | ingest の勉強記録（uv, 開発用 Postgres, Makefile, DB設計, fetcher/loader の作り, テスト） |
| [transform.md](transform.md) | transform（dbt）の勉強記録（書きかけ） |
| [memo_ingest.md](memo_ingest.md) | ingest のメモ（`00_MEMO` にあった初期のメモ） |

## アプリ本体への取り込み

学習版の ingest の書き方を、アプリ本体の `ingest/` に取り込んだ。
ただし **テーブル設計（`raw.weather_forecast`, 11項目, upsert）はアプリ本体のまま**にしている。
dbt モデル（雪崩リスク判定）とダッシュボードがその設計を前提にしているため。

取り込んだもの:

- `fetcher/weather.py`: `HOURLY_DATA` 定数、pydantic の `WeatherRecord`（strict）による型チェック、不正レコードのスキップとログ、`HTTPError` / `RequestException` の分けたハンドリング
- `loader/postgres.py`: SQL を `loader/sql/*.sql` に分離して `_load_sql()` で読む、`TABLE_COLUMNS`、`load_to_db(table_name, records, conn=None)`（テストで rollback できるように conn を外から渡せる）、`get_current_mountains()` / `sync_mountains()`（変化があった山だけ書き込む）
- `main.py`: `log_step` コンテキストマネージャで各ステップの経過時間をログ出力
- `tests/`: `test_weather.py` / `test_postgres.py` を本体の設計に合わせて移植

学習版との違い:

| | 学習版 | アプリ本体 |
|---|---|---|
| 天気テーブル | `raw.weather_information` | `raw.weather_forecast` |
| 時刻カラム | `time` | `forecast_time` |
| 天気の項目 | 3項目 | 11項目（雪崩リスク判定に必要） |
| raw への書き込み | insert-only（履歴を残す、最新は `ROW_NUMBER()` で解決） | upsert（同じ山・時刻は上書き） |
| `fetched_at` | unixtime（int） | timestamp（ISO8601 文字列） |
| 山マスター | 追記型、最新行を選ぶ | `name` UNIQUE で upsert（ダッシュボードの山追加も同じ前提） |

insert-only にするかどうかは [ingest.md](ingest.md) の「DBの設計」に考察がある。
本体を insert-only に寄せる場合は、dbt の stg で `ROW_NUMBER()` による最新解決を入れ、ダッシュボードの `raw.mountains` 操作も合わせて変える必要がある。

## テストの動かし方（アプリ本体）

```sh
cd ingest
# DB不要のテストだけなら（DBを使うテストは自動で skip される）
uv run python -m pytest -q

# DBを使うテストも回す: 開発用 Postgres を立てて環境変数で向ける
docker run -d --rm --name hiking-test-pg \
  -e POSTGRES_USER=admin -e POSTGRES_PASSWORD=password -e POSTGRES_DB=mountain_db \
  -p 127.0.0.1:55432:5432 postgres:17
DB_HOST=127.0.0.1 DB_PORT=55432 DB_USER=admin DB_PASSWORD=password DB_NAME=mountain_db \
  uv run python -m pytest -q
docker stop hiking-test-pg
```

DBを使うテストはテストごとに rollback するので、テストデータは残らない（`tests/conftest.py`）。
