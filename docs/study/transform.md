# ディレクトリ構成
```
transform/
    +-- models/
    |     +-- staging/
    |     +-- intermediate/
    |     +-- marts/
    +-- seeds/
    +-- tests/
    +-- snapshots/
    +-- macros/
    +-- dbt_project.yml
    +-- profiles.yml
    +-- main.py
```

# 方針

- スタート時: ingestでサンプルデータを取ってきた, non-prod-postgres.rawに入れてある
- 開発に際するデータの扱い方
  - A. `source` で `non-prod-postgres.raw` を使う
  - B. `dbt seed` でデータを入れる
  - dbtにおけるデータの入れ方は source, seed がある
    - source: すでに存在するテーブル
    - seed: リポジトリ内のcsvをテーブル化; 閾値設定、ローカルからの低頻度更新マスタ
  - Bのseedを使う方法だと ingest からの結合テストができなくなるし、そもそもdbtの設計意図とデータの扱い方が異なってしまう

# 勉強メモ

## dbtでの注意点

- dbtのモデル名はプロジェクト全体で一意にすること
  - RDBだとスキーマが名前空間を与えてくれるので stg.mountains, mart.mountains みたいなのは許される
  - でも `ref('mountains')` と書くと dbt はプロジェクト全体からこれを探そうとしてくる。
  - `ref('ref', 'model')` とすればモデル名が同じであってもコンパイルエラーは回避できる
    - ただ、複数名で開発する場合には名前を入れたスキーマを使う場合もある。するとmergeのたびに `ref()` のスキーマを書き換える羽目に
    - 書き換えを忘れたらコンパイルエラー
  - dbt labs 公式の style guide が推奨するのは、全レイヤーに同じ密度でプレフィックスをつけないこと
    - staging, intermediate は開発者しか見ないので、冗長でも由来がわかるようにする
    - self-documenting (名前を見ただけで系譜がわかるように)

| layer        | naming rule                  | example                          |
|--------------|------------------------------|----------------------------------|
| staging      | stg_<source>__<entity>       | stg_mountain_api__mountains      |
| intermediate | int_<entity>_<verb>          | int_mountains_ranked             |
| marts        | fct_<fact> / dim_<dimention> | fct_hiking_plans / dim_mountains |

もし、組織が大きくなったら or 大きい組織でやるなら `dbt Mesh` という dbt の multi-project機能があるので、それを使う

## ディレクトリ構成の考え方

**標準**

```
<project-name>
  +-- dbt_project.yml
  +-- profiles.yml
  +-- models/
  +-- seeds/
  +-- macros/
  +-- snapshots/
  +-- tests/
```

- これは　`dbt init <project-name>` すると `<project-name>/dbt_project.yml` が作られるため
- 今回はサービスディレクトリとして `transform` を作成しているので `transform/dbt_project.yml` が標準に従った形となる
- もし、モノレポで複数のdbtプロジェクトを持ちたい場合はネストさせてもいい `--project-dir` で指定できる
  - awsとgcpで動かすdbtを一つのリポジトリで管理するとか `transform/aws/`, `transform/gcp` みたいに

**profiles.ymlの置き場所**

探索順序

1. CLIオプション `--profiles-dir` で指定したところ
2. 環境変数 `DBT_PROFILES_DIR` で指定したところ
3. カレントディレクトリ
4. なにも指定しなければ `~/.dbt/` <- これがdbt公式の標準

今回の場合は3になる

4が公式の標準である理由、設計思想
- profiles.yml は接続情報/認証情報をもつファイルであり、個人/マシンごとに変わるモノ
- だからプロジェクトとは切り離すべき

これをコンテナでやるなら、dbtのサービスコンテナのルートに置くようにすればいいのかな  
とはいえ、先にカレントディレクトリは探索してくれるようになっているので認められてはいる

ただし気をつけるべきが
- .gitignoreでprofiles.ymlを入れないようにするか
- `en_var()` で環境変数から掬い取るようにするか

**profiles.ymlの書き方/注意点**

- `schema` はベーススキーマで、モデルがわで `+schema` を指定すると連結される
  - `schema: staging`, `+schema: marts` とすると `staging_marts` みたいになる
  - これは generate_schema_name マクロのデフォが {{ target.schema }}_{{ custom_schema }} になっているため
- 独立したスキーマを作りたい場合
  - `models/staging/`, `models/intermediate/`, `models/marts` なら `stg_tbl-name`,  `int_tbl-name`, `mart_tbl-name`
  - 方法1: `macros/generate_schema_name` を上書き。これはdbtのベストプラクティスガイドで紹介されている方法
  - 方法2: profiles.ymlのschemaに入れる名前を何か中立の名前にする.プロジェクト名とか `elt`, `dbt` とか無難なやつ

## Jinja (テンプレートエンジン) の書き方

Jinjaはそもそもテキスト生成のための道具、HTMLページを組み立てる用途で生まれた.  

- `{% %}` -> 文 (statement); 制御構文を書く場所、それ自体は出力をうまない
- `{{ }}` -> 式 (expression); 中の値を評価して、その結果を文字列として出力する


### `-%`, `%-` の意味

- タグとタグの間にある改行やインデントの空白はデフォでそのまま出力に含まれてしまう
- みやすく改行したものはJinjaからしたらただのリテラルテキスト

もし、以下のマクロを実行した場合 (custom_schema_name = None)

```
{% macro generate_schema_name(custom_schema_name, node) %}
    {% if custom_schema_name is none %}
        {{ default_schema }}
    {% else %}
        {{ custom_schema_name | trim }}
    {% endif %}
{% endmacro %}
```
出力結果: `\n  \n    staging\n  \n`

なので
- `{%-` このタグの手前にある空白・改行を削る
- `-%}` このタグの直後にある空白・改行を削る

### パイプ `|` の意味

- フィルタ（値の加工）を行う
- shellやrのパイプと同じ, 左の値を右に渡すって意味
- trimは前後の空白を消す関数


## 着手順序

1. ディレクトリを考える
2. （通常はDFDを考え、設計）
   1. どんなテーブルを作るか
   2. どのレイヤーに入れるか
   3. レイヤーを view | table | incremental | ephemeral のどれにするか
3. `profiles.yml`
   1. 接続情報の記載
4. `dbt_project.yml`
   1. ディレクトリ名
   2. モデルの設定書き込み
   3. 2.3 に書いたようにレイヤー別に一括指定もできるが、モデルファイル個別に `{{ config(materialized='view') }}` のように設定できる
5. `models/` の設定
   1. 開始場所の `staging` には `sources.yml` をおいておく

# dbtでの開発方法

## SQLを作る

- BigQueryやsnowflake, Redshiftみたいにコンソールが用意されてるならそこで書いてしまえばok
  - dbtでJinja入れたとに build してちゃんと入っているかを確認
- ０から開発なら下層から順番に作っていく
  - たとえviewにする予定であっても開発段階では実態テーブルを作っておけばいい、最後の単体テストとかで一回中身全消しして流す
- PostgresみたいにGUIがない、CLIの時は？
  - GUIクライアントを使う(DBeaver, TablePlus, pgAdmin, DataGrip), VSCodeの拡張機能(dbt Pover User, SQLTools)でもいい
  - `docker compose exec db pqsl` で中に入ってもok
  - まとめると
    - 検算手段
      - GUIあり: 標準コンソール
      - GUIなし: 自分で導入
    - dev環境の分離
      - GUIあり: プロジェクト・データベース単位
      - GUIなし: コンテナ、スキーマ単位
    - dev schemaの慣習 (チーム開発の場合)
      - GUIあり, なし共通: dbt_<username> schema
      - `generate_schema_name` マクロでtarget.schemaに個人名を混ぜると、全員同じテーブルに繋いでも衝突しない

## dbtで開発のループ　（ 実行　→ 目視検算　→ 修正　）　をどうやるか

1. dbt test: `unique`, `not_null`, `relationship`, `accepted_values` を dbt_project.yml で設定してモデル実行後に自動チェック
2. unit_tests (dbt 1.8+): 「この入力に対してこの出力になるはず」といった単体テストをYAMLで書ける
3. `dbt_utils.test_equal_rowcount` などのパッケージテストで、リファクタ前後の結果一致を保証
4. dbt のマクロとかで `{% if target.name == 'dev' %} WHERE <日付を絞るなどの条件>`　でコスト減らす

**SQLを一つ一つ確認していくには**

グラフオペレーターがあるのでそれを使う

- `dbt run --select mountains` これは `mountains.sql` 単体
- `dbt run --select +mountains` これは `mountains.sql` 自体とその上流
- `dbt run --select mountains+` これは `mountains.sql` 自体とその下流
- `dbt run --select +mountains+` これは `mountains.sql` に関係するもの全部
- `dbt run --select 1+mountains+2` みたいに数字をつければ、親1つ、子2つまでといった制御も可能

`run` より `build` の方が実用的とのこと, build は `run + test + seed + snapshot` をやってくれるから

**モデル名以外では**

- `dbt build --select staging.mountains` これは (models/staging/mountains.sql) を明示
- `dbt build --select staging` これは staging/ 以下を丸ごと
- `dbt build --select path:model/staging/mountains.sql` でパス渡し
- `dbt build --select tag:daily` で　yamlで `tag: daily` をつけている場合には、それを全部
- `dbt build --select staging,tag:daily` は staging/ で daily タグがついているもの (カンマは AND)
- `dbt build --select staging tag:daily` は staging/ か daily タグがついているもの (スペースは OR)

**他小ネタ**

- `dbt ls --select 1+mountains+2` で対象になるモデルを教えてくれる

## チーム開発の時には

- dev schemaに個人名を混ぜること
- CI (Github ActionsなどでPRごとに)　で `dbt build --select state:modified+` を実行して変更した下流だけを検証
  - Postgresセルフホストの場合はCI環境用に GitHub Actions の Service Containers 機能をつかって一時Postgresコンテナを毎回たてて捨てる
  - BigQuery/Snowflake の場合はプロジェクト/DBを切り替えるだけで済むので、セルフホストだとインフラ管理コストが乗る
- 本番昇格は dev shcema -> CI -> prod schema の段階を踏むのは同じ
- （CI/CDを自分で作ったことないGitHubActionとか何もわからんからここも勉強しないとな）
