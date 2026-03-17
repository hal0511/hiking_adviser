# =============================================================================
# Makefile
# よく使うdocker composeコマンドをショートカットにまとめたもの。
# `make <ターゲット名>` で実行できる。
# =============================================================================

# --------------------------------------------------------------------------
# 起動・停止
# --------------------------------------------------------------------------

# -d はdetachedモード。バックグラウンドで起動する。
# つけないとターミナルがコンテナのログに占有される。
up:
	docker compose up -d

# --build をつけるとイメージを再ビルドしてから起動。
# コードやDockerfileを変更したときはこちら。
up-build:
	docker compose up -d --build

# コンテナを停止して削除する。
# -v をつけるとvolumeも削除される（DBのデータも消えるので注意）。
down:
	docker compose down

down-v:
	docker compose down -v

# --------------------------------------------------------------------------
# ビルド
# --------------------------------------------------------------------------

# ingestイメージだけをビルドする。コードを変えただけならこっち
# --no-cache: キャッシュを使わず完全に再ビルド。依存関係の問題をリセットしたいときに使う。
build-ingest:
	docker compose build --no-cache ingest

# uv addしたならこっち
rebuild-ingest:
	docker compose down -v
	docker compose build --no-cache ingest

# dbtのビルド
build-transform:
	docker compose run --rm transform \
		uv run dbt build \
		--profiles-dir /app \
		--project-dir /app/dbt_project

# 失敗レコードもDBに保存する場合
build-transform-debug:
	docker compose run --rm transform \
		uv run dbt build \
		--store-failures \
		--profiles-dir /app \
		--project-dir /app/dbt_project

# --------------------------------------------------------------------------
# 実行
# --------------------------------------------------------------------------

# ingestを単発実行する。
# `docker compose run` は常駐しないコンテナを1回だけ実行するコマンド。
# `docker compose up` との違い: upはサービスとして起動、runは単発実行。
run-ingest:
	docker compose run --rm ingest

# --rm: 実行後にコンテナを自動削除。使い捨てコンテナの作法。

# --------------------------------------------------------------------------
# デバッグ
# --------------------------------------------------------------------------

# ログをリアルタイムで流す。
# -f はfollow（tailみたいなもの）。
# サービス名を指定しない場合は全コンテナのログが出る。
logs:
	docker compose logs -f

logs-ingest:
	docker compose logs -f ingest

logs-db:
	docker compose logs -f db

# コンテナの中に入る（デバッグ用）。
# exec: 起動中のコンテナでコマンドを実行する。
# bash が入っていない場合は sh を使う。
shell-ingest:
	docker compose exec ingest bash

shell-db:
	docker compose exec db psql -U admin -d mountain_db

# --------------------------------------------------------------------------
# DB確認
# --------------------------------------------------------------------------

# psqlでDBに接続してrawスキーマのテーブル一覧を確認する。
# \dt raw.* はrawスキーマのテーブル一覧を表示するpsqlコマンド。
check-db:
	docker compose exec db psql -U admin -d mountain_db -c "\dt raw.*"
