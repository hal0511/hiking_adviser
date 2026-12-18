## 環境構築

**python環境**
1. `uv init` でプロジェクトルートに以下が勝手に作られる
	- .python-version
	- main.py
	- pyproject.toml
	- README.md
2. python3.14になっていたので3.12にダウングレード
3.  `uv add requests psycopg2-binary` でライブラリ取得
	1. requests: APIのため
	2. psycopg2-binary: あとでpostgresに書き込むため
4. `uv add --dev pytest`
	1. `--dev` は開発の時にだけ必要なライブラリのオプション