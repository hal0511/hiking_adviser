# 作る順序

1. 機能ごとにディレクトリ作る
   - ingest: データの取得
   - transform: データの加工（dbt_project）
     - ここでPostgres立ち上げる必要があるが、今回は機能別開発（最後にcomposeする）方針を実施する
     - そのため、docker runで単発コンテナを立てる
2. ingestに移動して `uv init`, `dockerfile`
   - データ取得だけなので簡単だからこっちから
   - 単体テストまでやってしまう
   - サンプルデータを作る -> non-prod-postgres.rawにデータ入れた
3. transformに移動して `uv init`, `dockerfile`
   - sourceに2で作ったサンプルデータを開発用データとして渡してあげる
4. docker-composeを作る
   - postgresコンテナを立ち上げて
   - ingestと繋げる
   - transformと繋げる（dbt testで動作確認）