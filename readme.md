# 登山天気ダッシュボード

山岳気象の予報・実績を一覧できるブラウザアプリ。翌日の登山可否判断を支援する。

---

## 起動方法

```bash
docker-compose up --build
```

ブラウザで http://localhost:8050 を開く。

> 初回起動時は ingest（天気データ取得）と transform（dbt）が完了してから dashboard が立ち上がる。

---

## 使い方

### 山の登録・解除

- **「+ 山を追加」ボタン** → 山名・緯度・経度・標高を入力して追加
  - 追加直後に Open-Meteo から天気データを取得してグラフに反映される
  - 緯度・経度は Google マップで場所を右クリックすると確認できる
- **チェックボックス + 「登録解除」ボタン** → リストから複数選択して一括削除
  - 対応する天気データも合わせて削除される

### 表示する山を絞り込む

- **「グラフを表示する山」ドロップダウン**（地図の上）で表示対象を選択
  - 選択した山はオレンジ、クリックで選んだ山は赤、非選択はグレーで地図に表示
  - 未選択の場合は全山表示

### 山を選択してグラフを見る

- 地図または左下リストの山名をクリックすると選択状態になる
- 選択した山を中心に距離順で並び替えたグラフが右側に表示される

### 明日のサマリーカード

グラフエリア上部に翌日の予報サマリーが表示される。

| カード枠色 | 条件 |
|---|---|
| 緑 | 最大風速 15m/s 未満 |
| オレンジ | 最大風速 15m/s 以上 |
| 赤 | 最大風速 20m/s 以上 |

### グラフのコントロール

| 項目 | 説明 |
|---|---|
| 第1軸（左）/ 第2軸（右） | 気温・降雪量・風速風向・降水確率・雲量から選択。2軸同時表示可 |
| 粒度 | 1h / 3h / 6h / 12h で時間集約を切り替え |
| 表示期間 | -7日〜+7日の範囲でスライダー調整（デフォルト: 過去3日〜7日後） |

---

## ディレクトリ構成

```
.
├── docker-compose.yml
├── makefile
├── readme.md
│
├── docs/
│   └── study/                       # 勉強の記録（ingest / transform の学習ノート）
│
├── ingest/                          # データ取得・DB投入（Lambda / Dataflow 相当）
│   ├── Dockerfile
│   ├── pyproject.toml
│   ├── main.py                      # エントリーポイント（ステップごとの経過時間をログ出力）
│   ├── fetcher/
│   │   └── weather.py               # Open-Meteo API 取得・pydantic で型チェック
│   ├── loader/
│   │   ├── postgres.py              # raw層への投入・スキーマ管理
│   │   └── sql/                     # CREATE / UPSERT / SELECT の SQL ファイル
│   └── tests/                       # pytest（DB不要のテスト + DBを使うテスト）
│
├── transform/                       # dbt による3層変換（dbt Cloud / Dataform 相当）
│   ├── Dockerfile
│   ├── pyproject.toml
│   ├── profiles.yml
│   └── dbt_project/
│       ├── dbt_project.yml
│       ├── macros/
│       │   ├── generate_schema_name.sql
│       │   └── risk_levels.sql      # 雪崩リスク判定ロジック
│       ├── models/
│       │   ├── stg/
│       │   │   └── stg_weather_daily.sql   # raw → 日次集約
│       │   └── out/
│       │       ├── out_avalanche_risk.sql  # リスクスコア算出
│       │       └── out_mountain_summary.sql # ダッシュボード向け最終テーブル
│       └── tests/
│
└── dashboard/                       # Dash アプリ（Looker / Metabase 相当）
    ├── Dockerfile
    ├── pyproject.toml
    ├── app.py                       # エントリーポイント・コールバック定義
    ├── assets/
    │   └── style.css                # グローバルスタイル（緑×青テーマ）
    ├── components/
    │   ├── layout.py                # ページレイアウト定義
    │   ├── map.py                   # 地図コンポーネント
    │   ├── chart.py                 # 天気推移グラフ（デュアルY軸対応）
    │   └── advisor.py               # LLMアドバイザー（未実装）
    ├── data/
    │   └── query.py                 # PostgreSQL クエリ・Open-Meteo 取得
    ├── llm/
    │   ├── client.py                # Ollama API クライアント
    │   └── prompt.py                # プロンプト生成ロジック
    └── utils/
        └── geo.py                   # ハバーサイン距離計算
```

---

## データフロー

```
Open-Meteo API
      ↓
  ingest（起動時に実行）
      ↓
raw.weather_forecast  /  raw.mountains
      ↓
  transform（dbt: raw → stg → out）
      ↓
out.out_mountain_summary
      ↓
  dashboard（常時起動）
```
