# アプリ概要
1. 天気予報や記録を収集して次に登る山選びに役立てたい
2. 山リストは登録しておく
    - 山リストはgoogle mapのリストと同期できると良い
    - google mapのAPIは認証がやや面倒らしいので後回しok
    - 初めは山探し必要な名称などで
3. データソースの候補
    - Open-Meteo
    - 気象庁
    - tenki.jp
4. mapへのプロットでGUIにできると良い
    - BIよろしく使いたい
5. llmの処理挟めるといいね
6. ブラウザアプリの形式をとりたい
    - Dashがいいらしい

# 勉強したいこと
- Python BIのフレームワーク
- パイプライン (source -> postgresql -> dbt -> bi)
- docker-compose

# ざっくりフェーズ分け

Phase 1: パイプライン基盤  
  └─ 天気データ取得 → Postgres → dbt  

Phase 2: LLM連携  
  └─ dbt処理済みデータ → Ollama → 山行アドバイス  

Phase 3: ダッシュボード  
  └─ 地図表示 + 天気推移 + LLM出力  

Phase 4: (余裕あれば)  
  └─ トレーニング記録との統合  

# ディレクトリ構成
```
project/
├── Makefile
├── docker-compose.yml
└── ingest/
    ├── Dockerfile
    ├── pyproject.toml
    ├── main.py                  ← 指揮者。薄く書く
    ├── fetcher/
    │   ├── __init__.py
    │   └── weather.py           ← Open-Meteo API取得
    └── loader/
        ├── __init__.py
        └── postgres.py          ← raw層への投入
```

```
dashboard/
├── Dockerfile
├── pyproject.toml
├── app.py                  # エントリーポイント（薄く書く）
├── components/             # UI部品
│   ├── __init__.py
│   ├── map.py              # 地図コンポーネント
│   ├── chart.py            # 天気推移グラフ
│   └── advisor.py          # LLMアドバイザー
├── data/                   # DBアクセス
│   ├── __init__.py
│   └── query.py            # Postgresへのクエリ
└── llm/                    # LLM連携
    ├── __init__.py
    ├── client.py           # Ollama APIクライアント
    └── prompt.py           # プロンプト生成ロジック
```