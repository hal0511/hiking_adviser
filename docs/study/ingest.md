# ディレクトリ構造

```
ingest/
  +-- fetcher/
  |     +-- weather.py                          # API呼び出し + レスポンスのパースを担当
  +-- loader/
  |     +-- postgres.py                         # DB接続 + 書き込み/読み取りを担当
  |     +-- sql/
  |           +-- create_raw_mountains.sql
  |           +-- create_raw_weather_information.sql
  |           +-- insert_raw_mountains.sql
  |           +-- insert_raw_weather_information.sql
  |           +-- fetch_latest_mountains.sql    # raw.mountainsの最新状態を解決する
  +-- tests/
  |     +-- fixtures/                           # APIレスポンスのサンプル, SQLテスト用サンプル
  |     +-- test_weather.py
  |     +-- test_postgres.py
  +-- Dockerfile
  +-- Makefile                                  # 開発用postgresコンテナの操作をまとめたもの
  +-- main.py                                   # fetcher -> loaderのオーケストレーション
  +-- pyproject.toml
  +-- uv.lock
  +-- .python-version
  +-- README.md
```

# 勉強の記録

## 環境構築

**python環境**

1. `uv init` でプロジェクトルートに以下が勝手に作られる
   - .python-version
   - main.py
   - pyproject.toml
   - README.md
2. python3.14になっていたので3.12にダウングレード(最新にこだわる理由がなければ、ライブラリの対応状況が枯れてるバージョンを選ぶ方が学習では無難)
3. `uv add requests psycopg2-binary` でライブラリ取得
   1. requests: APIのため
   2. psycopg2-binary: あとでpostgresに書き込むため
4. `uv add --dev pytest`
   1. `--dev` は開発の時にだけ必要なライブラリのオプション
   2. `pyproject.toml` の `[dependency-groups] dev = [...]` に入る。本番実行には不要なので、Dockerイメージを軽くする・依存関係の意図を明確にする目的で分ける
5. `uv add pydantic` (後述、外部APIレスポンスのガード用)
6. `uv add python-dotenv` (後述、`.env`読み込み用)

**Postgres環境**

- 最終的にはcomposeで全サービスを繋げるけど、「ingestだけ開発する」目的なのでここだけで完結させるDBサービスが欲しい
- なので、`docker run` で単発コンテナを立てて接続テストなりを行う

要考慮事項として、接続先ホスト名が環境によって異なってくる点がある
- ここで開発として単発コンテナを動かすときは `-p 5432:5432` で `localhost:5432` としてホストに公開している
- composeでingestもコンテナとして別で動かす時、DBは `localhost` ではなく `db` (composeで定義するサービス名) になる
- **これを`ENVIRON=non-prod`のような環境判定フラグで分岐させる案も検討したが、不採用にした**
  - 理由: 「本番/非本番」の2値だけでなく、実際は「ローカルでベア実行」「compose」「将来のステージング/本番」と動く場所が複数ありうる。分岐ロジックで値を決めると、環境が増えるたびにコード側の`if`が増えていく
  - 12-factor appの原則(「configはコードの中で分岐して決めるのではなく、実行環境ごとに直接与えられるべき」)に則り、**分岐ではなく「環境ごとに正しい値を直接注入する」**方針にした
  - 実際の落とし所 → 下記「loader.postgresつくり」の設定値の項を参照

postgresのコンテナ立ち上げるコマンド書くの面倒 & 学習コードとして残したいので, `ingest/Makefile` を作って書いておく.

データベースの設定値はプロジェクトルートの `.env` に書いて
- Makefile では `include <path>` `export` で読み込む
- `ingest/loader/postgres.py` からは `dotenv` で読み込む
- 最終的な `/docker-compose.yml` は標準で読み込み機能があるので気にしなくておk
- ただし `DB_HOST` だけは `.env` に書かない(上記の通り、環境ごとに変わる値のため)

Makefileに書いておくコマンド
- `db-run`
  - コンテナを新しく作って起動する
- `db-start`
  - stopの後、コンテナが残っていたらこっち(`db-run`は同名コンテナがあるとエラーになるので)
- `db-shell`
  - ポスグレに入って実際にもろもろ確認するとき
    - `docker exec -it`: 対話型シェルで操作（これでコンテナに入る）
    - `psql -U <user-name> -d <db-name>`: psqlのオプション
    - 中に入ったら使えるコマンド
      - `\l`: DBの一覧
      - `\dn`: スキーマ一覧(`\dt`だけだとsearch_path外のスキーマ、例えば`raw`のテーブルは出てこないので注意)
      - `\dt <schema>.*`: 指定スキーマのテーブル一覧
      - `\d <table-name>`: テーブルのカラム定義
      - `\q`: 終了
- `db-stop`
  - コンテナの一時停止(データは消えない)
- `db-rm`
  - コンテナの削除(中のデータも消える)
  - 作り直しがあると便利（テストデータを一気に削除、スキーマの作り直し）
- `db-schema`
  - `loader/sql/create_*.sql` を全部流してスキーマ・テーブルを作る
  - ただし `CREATE SCHEMA raw` 自体はここに含めていないので、`raw`スキーマが無い状態で単体実行すると失敗する(`setup_schema()`はPython側でスキーマ作成も含めてるので問題なし)
- `db-query`
  - `FNAME=<拡張子なしファイル名>` で `loader/sql/` 内の任意のSQLを実行する
  - `create_*.sql` のような単体で完結したSQLには使えるが、`insert_*.sql` は `%s` というpsycopg2専用プレースホルダを含むテンプレートなので、直接流すと構文エラーになる(Python経由での実行が前提)

`.PHONY`について: `db-run`のような「ファイルを作らないターゲット」は`.PHONY`に登録しておく。同名ファイルが偶然存在するとMakeが「更新不要」と誤解するのを防ぐため。コマンドが増えて1行が長くなったら、`\`で改行するか、`.PHONY:`を複数回に分けて書ける(依存リストは合算される)。

**DBの設計**

- rawスキーマのテーブルは insert-only とする
  - medallion architecture の原則として、bronze(raw) は「何をいつ受け取ったか」の記録であり、書き換えてはいけない
  - 実務では「山の緯度経度が変わったことにどれだけ価値があるのか、最新だけ持っていればよくないか？」として upsert が選択されることもある(マスタ/ディメンションデータは、事実・イベントデータ(天気観測など)と違って、履歴の価値が薄いことが多いため)
  - ただし、今回は勉強目的もあるので原則を遵守し、rawはinsert-only、「最新状態への解決」は上位層(今回はdbtの代わりにloaderの中で簡易的に)で行う方針にした
  - PKとして使えるものがない、または数が少なく不要であっても、後々でバックで必要になるかもだから用意しておく
  - 今回は連番をもつidを使用。連番はpostgres側で自動採番してもらう
  - [PostgreSQLで連番を自動生成するIDENTITY列](https://future-architect.github.io/articles/20241113a/)

## fetcher.weatherつくり

- 関心の分離でディレクトリ構成を考える
  - 「取得する」, 「渡す（保存する）」, 「加工する」
  - 「加工する」はdbtにお願いするので（[ref\|作る順序](build_order.md)）、ingestとしては「取得する」「渡す（保存する）」
- まずは簡単な天気を取得する部分を作っていく

**weather.py**

1. 入出力の形を決める
   1. 戻り値がそのままloaderの入力に直結する
   2. リストで渡して辞書で返す、そのままDBに渡しやすい形にする
      - input: List[Dict]
        ```python
        [{'name': ..., 'latitude': ..., 'longitude': ..., 'elevation': ...}, ...]
        ```
      - output: List[Dict] (1山1時刻 = 1レコード)
        ```python
        [{
            'fetched_at': fetched_at,
            'mountain_name': name,      # キーは固定、値として山名を入れる
            'latitude': lat,
            'longitude': lon,
            'elevation': el,
            'time': time_str,
            ...
        }, ...]
        ```
      - **最初、`'mountain-name1': name` のようにキー名の方に山名を埋め込んでしまうミスをした。山ごとの区別は「配列の要素が複数ある」ことで表現し、各要素の中のキーは常に固定にする**(DBに投入する時、キー名 = カラム名として扱うため、揺れると投入できない)
   3. loaderはDBへの投入系だけにするので加工はfetcherの役割
2. 大事なこと
   1. timeoutを必ず入れること(無いとAPIが応答しない場合にプロセスが無限に待つ)
   2. レスポンスのHTTPステータスは必ず確認すること(`raise_for_status()`)
   3. loggerを使う癖をつける(printではなくloggerを使うと、レベルで重要度を分けられる・後から出力先を切り替えやすい)
   4. 外部APIに依存する関数はモックを使ってテストすること
3. 一回 `if __name__ == '__main__':` の下でAPI叩いてみてレスポンスの形を確認する(「1回きりの偵察」)
   1. API叩いて、fixturesとして `tests/fixtures/open_meteo_sample_response.json` として保存
4. モックを用意する必要のない「APIレスポンスをパースする関数」から作る
   1. データは3-1で作ったfixtureを使えばok
   2. とりあえず `fetcher/weather.py` の `if __name__ == '__main__'` で確認しつつ書く
   3. `tests/test_weather.py` に移植＆assert作って確認する方針
      1. `uv run pytest` やったら `No module named fetcher` と言われる。原因は `tests/*.py` から見て `fetcher/` がPythonの検索パス(`sys.path`)に乗っていないため
         - pytestは「テストファイルのあるディレクトリ」を基準にsys.pathを解決するので、`tests/`に`__init__.py`が無いと`tests/`だけがpathに乗り、親の`ingest/`(fetcherの場所)までは遡らない
         - 直し方: `pyproject.toml` に `[tool.pytest.ini_options]` で `pythonpath = ["."]` を書く(空の`conftest.py`を置く方法もあるが、意図が伝わりにくいので不採用)
      2. 止めたいところで `breakpoint()` を入れて `uv run pytest -s` すると、そこで対話型モードに入れて中身を確認できる
   4. 型のチェック(欲しいカラムが揃っているか、指定したデータ型であるか)に `pydantic` を使う
      1. `typing.TypedDict` は型チェッカー(静的解析)でしか検証されず、実行時には何もチェックしない。外部APIのレスポンスのような「実行時にしか分からないデータ」を検証したいなら、実行時にバリデーションする`pydantic`が必要
      2. `model_config = ConfigDict(strict=True)` を入れる。デフォルトは型を自動変換(coerce)しようとするので、これが無いと「本来数値のはずが文字列で返ってきた」というAPI異常の兆候を握りつぶしてしまう
      3. **検証はするが、`_parse_hourly`の戻り値の型(`list[dict]`)は変えない方針にした**。`WeatherRecord.model_validate(record)`で検証した後、`.model_dump()`でdictに戻してから返す。理由: Pydanticを入れた目的は「境界での門番」であって、型付きオブジェクトを全層(loaderまで)に伝播させることではないため。一度これを忘れて`WeatherRecord`のまま返してしまい、テストで`AttributeError: 'WeatherRecord' object has no attribute 'keys'`になった
   5. `tests/test_weather.py::test_perse_hourly_convert_to_flat_records` で確認する項目
      1. 件数が合っているか
      2. キーが揃っているか
      3. 値が正しいインデックスと対応しているか(1件目だけでなく2件目以降も見ないと、ズレたバグに気づけない)
      4. 固定の値が全レコードで一致しているか
      5. `fetched_at`のように実行時刻に依存して変化する値は、厳密一致ではなく型・妥当性チェックに留める(でないとflakyなテストになる)
5. 次はAPI呼び出し(`_fetch_single`)
   1. `resp.raise_for_status()` で 4xx/5xxの時に例外を上げてもらう
   2. 上位でキャッチさせたいので投げっぱなし、try-exceptしない(「問い合わせるだけ」の機能に責務を絞る。判断材料を持たない場所でキャッチしない、という設計原則)
   3. testは `MagicMock` 使って `requests.get` を差し替える
      1. そのままだと本物の `requests.get` を呼んでしまうので `patch()` で入れ替える
         - `patch("fetcher.weather.requests.get", ...)` の対象は「定義元」ではなく「**使われている場所**」(weather.pyの中で見えているrequests.get)
      2. チェックするのは
         1. 何を渡したか(timeout、パラメータ項目、値が入れ替わってないか)
         2. 例外を投げたら伝播させられるか(`pytest.raises`。`try/except + assert False`でも同じことができるが、`pytest.raises`の方が標準的)
6. 最後に山の数だけAPIを呼び出す関数(`fetch_weather`)
   1. ログをとることにする（開始、エラー）
      1. `HTTPError`を `error` にするか `warning` にするか問題
         1. `warning` は処理を継続する（＝全体としては成功）場合。「気に留めておいてね」
         2. `error` は放置すべきではない事象
         3. 「1座こけても全体としては動く」設計に忠実なら`warning`が筋が通るが、天気アプリの目的上「取れないと困る」ので「運用上見逃したくない」観点から`error`を採用。**どちらが絶対的に正しいという話ではなく、運用でどう扱いたいかのトレードオフ**
      2. `logging.error(...)`(ルートロガー)と`logger.error(...)`(モジュール専用ロガー)を混同して書いてしまったことがあった。前者だとモジュール単位のログレベル設定が効かないので注意
   2. testで何を確認するか
      1. こけても次に行くか
      2. エラーログが吐かれるか。開始ログは取らなくても更新日時でわかるので優先度低
         1. エラーの確認：pytestの `caplog` fixtureを使う
            - **デフォルトだと `INFO` レベルのログは拾えない**（ルートロガーのデフォルト閾値が`WARNING`のため、`INFO`はロガーの時点で握りつぶされ、どのハンドラにも渡らない）。`caplog.at_level(logging.INFO)` で該当ブロックだけ閾値を下げる必要がある
         2. こけても次に行くかは2座分渡して1個目をこけさせ、出力が後の1座だけになるか確認
            1. `side_effect`に`_fetch_single`の代わりの関数を渡して実施（`_fetch_single`は別でテスト済みなのでモックしてOK）
            2. `side_effect`にはリスト（呼び出し順に消費）か、関数（引数を見て自分で判断）が渡せる。後者の方が「どの入力なら失敗するか」がテストコードから読み取れて可読性が高い

## loader.postgresつくり

1. dbの設定値
   1. 基本はプロジェクトルートの `.env` から取ってくるが, `DB_HOST` は環境（ローカル or compose）で変わるので `.env` には入れない
      1. compose.ymlの各サービスに `DB_HOST: db` をハードコードすると、コンテナ内の環境変数として`DB_HOST=db`が設定される
      2. `load_dotenv()` はすでに設定済みの環境変数を上書きしない(デフォルト挙動)
      3. この仕様を使って、`os.environ.get('DB_HOST', 'localhost')`と書いておけば「composeで動く時はcompose側の値、ローカル単体実行の時はデフォルトのlocalhost」を、コードを分岐させずに自動で切り替えられる
   2. テストはちゃんと繋がるか(`_get_connection`)
      1. エラーハンドリングの設計: 最初、接続失敗を`_get_connection`内でtry-exceptしてログに残す実装にしたが、**例外を投げ直さず握りつぶしてしまい、呼び出し元(テストや`__main__`)が失敗を検知できなくなるバグ**を作った
      2. 直した設計方針: `_get_connection`は「判断材料を持たない低レベルの関数」なので、キャッチせず投げっぱなしにする。エラーを検知・ログ・対応判断する責任は、判断材料を持つ最上位(`main.py`)に集約する
         - weatherの「1座こけても継続」とは対照的に、DB接続失敗は「全体が無意味になる」性質の失敗なので、部分的に握りつぶす選択肢がそもそも無い
2. sqlは `loader/sql/*.sql` で持たせておいて読み込んで実行する方式にした
   1. メリット: SQLの構文ハイライトが効く、`psql`で直接流して動作確認できる、git diffがSQLとして素直に見える、dbtで書くSQLファイルの予行演習になる
   2. `_load_sql(fname, sql_dir=...)` でコメントアウト(`/* ... */`)を正規表現で除去してから返す
   3. テストは「sqlファイルを読み込める」「コメントアウトを消せる」を確認
3. `insert into` の部分をどう組み立てるか問題（テーブル名、カラムを動的に埋め込むか）
   1. `psycopg2.sql.SQL` / `sql.Identifier` を使えば、テーブル名・カラム名もプレースホルダ的に安全に組み立てられる(`%s`は値専用で、識別子には使えないので注意。識別子を`%s`に渡すとpsycopg2はそれを文字列値として扱おうとして構文エラーになる)
   2. ただしこの規模（2テーブル）でやると、SQLファイルが実行時まで存在しないテキストになり、目視レビューや`psql`での直接実行ができなくなる。数十テーブルを汎用的に扱うELTツール(Fivetran等)なら報われるが、今回は割に合わない
   3. なので、テーブル名・カラム名を書いたsqlファイルをそのまま用意して、`psycopg2.extras.execute_values` で値だけ渡す方式にした
4. rawに登録されている山ごとの最新状態を取得する関数(`get_current_mountains`)を用意する
   - `raw.mountains`はinsert-onlyなので、「今の正しい状態」は`ROW_NUMBER() OVER (PARTITION BY name ORDER BY created_at DESC)`(または`DISTINCT ON`)で解決する必要がある
   - `ROW_NUMBER()`はPostgres専用でなく標準SQL(BigQuery/Snowflakeでも同じ書き方が通る)なので、Postgres専用の`DISTINCT ON`より汎用性が高く、dbtでも同じ書き方をよく使うためこちらを採用
   - `NUMERIC`型のカラムはpsycopg2だと`Decimal`型で返ってくる。`Decimal('35.97') == 35.97`が`False`になることがある(floatは10進数の値を正確に表現できないため)。DBから取り出した値を比較に使う場合は`float()`で変換してから比較しないと、値が同じなのに「変化あり」と誤判定するリスクがある
5. 変化があった山だけをrawに登録する関数(`sync_mountains`)を用意
   - rawをinsert-onlyにした結果、「変化がなくても毎回登録し直すと重複が無限に積み上がる」問題が発生する。これに気づいたのは、実際に`main.py`を複数回相当の運用を想定して考えたとき
   - `get_current_mountains`で取得した最新状態と、渡された値を比較し、違えばinsert対象に追加、同じならスキップする、という設計にした。**これは実質、dbtの`snapshot`機能(SCD Type2の追跡)が内部でやっているのと同じロジック**
   - **実装時、`if to_insert: load_to_db(...)` が `for` ループの中に入ったままになっており、山を処理するたびに`to_insert`(リセットされない)がどんどん膨らんで重複insertされる、というインデントのバグを作った。単体テスト(1件だけのフィクスチャ)では発覚せず、`main.py`を複数の山で実際に動かして初めて気づいた**
6. コネクションの持ち回り方(`conn=None`引数)
   - テストで「実際にpostgresに送って確認したいが、ゴミデータを残したくない」という要求がある
   - `with conn:` (`with`ブロックを抜けると自動commit)の書き方だと、テストの外からロールバックできない
   - なので `conn=None` を引数に追加し、外から渡されなければ自分で作ってcommit・closeまで面倒を見る、渡されたら一切commit・closeしない(呼び出し元に委ねる)という設計にした(依存性注入)
   - テスト側は自前の`conn`を渡し、最後に`conn.rollback()`することで、実際にDBへ書き込みながらも何も残さないテストが書ける
   - 読み取り専用(`get_current_mountains`)は、そもそも書き込みが無いので`commit`は不要。`conn`を外から渡された場合は`close`もしない(所有者はあくまで呼び出し元)
   - 余談: `psycopg2.extensions.connection`は拡張モジュール(C実装)のため、`conn.commit`を`conn.rollback`に動的に差し替える(モンキーパッチ)ことはできない(`AttributeError: object attribute 'commit' is read-only`)。Pythonで書かれた関数は大抵差し替えられるが、C実装の組み込み型は基本的に不可
7. `created_at`の罠：`NOW()`はトランザクション開始時刻に固定される
   - `mountains.created_at`に`DEFAULT NOW()`を使っていたが、**`NOW()`は同一トランザクション内で何度呼んでも同じ値を返す**(トランザクション開始時刻で固定されるため)。同じトランザクション内で同じ山を2回INSERTするテストを書くと、`created_at`が同じ値になり「どちらが最新か」を安定して判定できない
   - `clock_timestamp()`に変更。こちらは呼ぶたびに本当の現在時刻を返す
8. `TABLE_COLUMNS`の持たせ方：最初 `list[dict]`(`[{'name': ..., 'columns': [...]}, ...]`)で書き、`get_columns()`という検索用関数を自作していたが、`dict`(`{'mountains': [...], ...}`)に直した
   - 「名前で検索して対応する値を取り出す」という処理は`dict`の得意分野そのもの。「リストの中から特定フィールドが一致するものを探す」コードを書いていたら`dict`にした方がいいサイン
   - (dbtの`sources.yml`のように、属性が`name`以外にもたくさんある場合はlist-of-objectの方が自然になるケースもある。今回は`name`+`columns`の2つしかなく、`name`が完全に検索キーだったのでdict向きだった)
9. テスト設計
   1. 確認したいこと
      1. テーブル名が違う場合に `ValueError` が上がるか（f-stringで組み立てる。`raise ValueError(msg, arg)`のように`logger`と同じ感覚で書くと`%s`は自動整形されないので注意）
      2. レコードがない場合にスキップできるか、ログにwarningが残るか。DBに繋ぎにいくことすらしないか(`assert_not_called()`)
      3. `execute_values`に渡すSQLの中身が正しく組み立てられるか(カラムの順番が想定と合っているか)
         - `execute_values`自体をモックするテストは書けるが、**SQLが本当に構文として正しいか・カラム名が実在するかは検証できない**(モックはSQLをPostgresに一切送らないため)。実際、タイポ(`excute`)やテーブル名のコピペミス、カンマ抜けは全部モックでは検知できず、実際にpostgresへ投げて初めて見つかった
      4. DBにinsertできるか（postgresに送ってくれるか、SQL文が間違っていないか）
         1. これは実際にpostgresに繋げてデータを送らないと確認できないが、やったらゴミが溜まっていく
         2. なので「トランザクションに包んで」「最後にロールバック」で書き込みを確定させずに終える
         3. これをやるには "with を抜けたら自動commit" の書き方は使えない、コネクションは外から入れる（6番を参照）
      5. 最新のデータが取れるか（7番の`clock_timestamp()`の話に依存）
      6. データを重複なく入れることができるか（5番の`sync_mountains`のテスト。「変化なしでスキップ」「変化ありでinsert」の両方を確認する。片方だけだと壊れ方に気づけない）

## main作り

- 欲しい山の情報を渡して、DBに入れる一連が `ingest` の役割
- 新しい山の追加は当初以下の2オプションを検討した
  - `stg.mountains` に存在する山全部から取る
  - `main` の引数として渡す
  - → **`stg`案は不採用**。docker-composeの実行順序は `db → ingest → transform(dbt) → dashboard` で、`stg`は`transform`が作るもの。`ingest`が`transform`の成果物である`stg`に依存すると、パイプラインの流れ(上流→下流)を逆流させる循環依存になってしまう
  - 最終的な設計：
    - `DEFAULT_MOUNTAINS`（初期シード、`main`の引数で上書き可能。テストでも使える）
    - `sync_mountains`で変化があった山だけ`raw`に追記
    - `get_current_mountains`で`raw`から最新状態を解決し、それを天気取得の対象にする
    - `raw`(自分より上流)には依存するが、`stg`(自分より下流)には依存しない、という原則を守れる構成になった
- ログ設計：各ステップの開始と終了(所要時間つき)を残す
  - 終了ログだけだと「どこまで進んだか」の範囲しか分からず、「今どこで止まっているか(ハングしているか)」が特定できない。開始ログも残すことで、最後に出たログが「開始」なら"そのステップの中で止まっている"、「終了」なら"次のステップに進む前に落ちた"と切り分けられる
  - `[N/M] ステップ名: start/done (所要時間)` という形式にした。後で気づいたが、dbt自身のログもまさに`N of M START ... / N of M OK ... [... in Xs]`という同じ形式（着想は独立していたが、業界の標準的なパターンと一致していた）
  - `@contextmanager` + `with log_step(...):` で、各ステップの前後に自動でstart/doneログを挟む共通化をした。ステップ固有の情報(件数など)は`with`ブロックの中で別途`logger.info()`する
- `main()`自体は自動テストしない方針にした
  - 中身がほぼ「既にテスト済みの関数を順番に呼ぶだけ」で、新しいロジックがない
  - 全部モックして「呼び出し順」を検証するテストは書けるが、実装の詳細に張り付いた壊れやすいテストになりがちで、しかも一番知りたい「本当に繋がって動くか」は検証できない（モックがある限り、本物のAPI・DBとの不整合には気づけない）
  - 代わりに、`if __name__ == '__main__': main()` で実際にDB・APIに対して1回通しで動かして確認する方針にした
- **命名規則の統一で1回踏んだ地雷**：`fetcher.weather`側は`lat`/`lon`/`el`という独自の短縮名、`loader.postgres`側はDBカラム名に合わせた`latitude`/`longitude`/`elevation`という、**モジュールごとに違う「山を表す辞書」のキー名の流儀**を使っていた
  - それぞれのモジュール単体のテストは、それぞれ自分の流儀で一貫したテストデータを使っていたので、この食い違いには気づけなかった
  - `main.py`で両方を繋いで実際に動かして初めて`KeyError`で発覚。これも「モックだけでは繋ぎ込みのミスマッチは見つからない」の実例
  - ルールを統一：**辞書のキー(名前)として使うときは必ずフル表記(`latitude`, `longitude`, `elevation`)。内包表記のループ変数のような一時的な変数名としてなら省略形(`lat`, `lon`, `el`)を使ってよい**

## 外部APIに依存する関数のテストについて（一般論のまとめ）

**なぜ本物のAPIを叩いてテストしてはいけないのか**

まず「やらない理由」から。テストで毎回本物のOpen-Meteoを叩くと：

- 遅い：ネットワーク往復が入るので、テストが増えるほど実行時間が伸びる
- 不安定：API側が落ちてる、ネットワークが不調、レート制限に引っかかる、といった自分のコードとは無関係な理由でテストが落ちる（＝ flaky test）
- 再現性がない：APIは「今の天気」を返すので、昨日と今日で違う値が返る。「この入力ならこの出力になるはず」というテストの前提が成り立たない
- CI環境の制約：CIサーバーが外部ネットワークにアクセスできない設定の場合もある

なので鉄則は「ネットワーク越しにAPIを呼ぶ部分」と「データを変換するロジック」を関数として分離し、後者だけを本気でテストすること。

**技法1：変換ロジックは「モック不要」で直接テストする**

`_parse_hourly(mountain, data)` のような「入力→出力」が純粋に決まる関数（ネットワークにもDBにも触らない）は、APIのレスポンス例をそのままPythonの辞書として書いてテスト可能。これがモックすら要らない、一番簡単で一番価値の高いテスト。

**技法2：HTTP通信部分は requests.get を「差し替える」**

実際に`requests.get()`する関数は、本物の代わりに偽物(モック)を返すようにする。テストの間だけ自分が用意した偽物にすり替える(`unittest.mock.patch`)。

**技法3：異常系のテストも忘れずに**

正常系は目視でも気づきやすいが、異常系(API失敗時の挙動)はテストがないと見落とされがち。「例外を握りつぶさず伝播させられるか」「1件失敗しても他は継続できるか」を確認する。

> 上記の技法は`loader.postgres`側にも同じ考え方で応用した(`psycopg2.connect`や`execute_values`をモックする／実際にDBに繋いでロールバックする、の使い分け)。「モックで確認できること」と「本物に投げないと確認できないこと」を区別する、という軸はDB操作でも共通していた。
