/*
    山マスターテーブル
    - ユーザーがダッシュボードから追加した山もここで管理する
    - name を UNIQUE にして upsert (ON CONFLICT (name)) の対象にする
      ダッシュボード側 (dashboard/data/query.py) も同じ前提で INSERT ... ON CONFLICT (name) している
    - created_at は自動付与。レコード作成日時はとりあえずつけたい
*/
CREATE TABLE IF NOT EXISTS raw.mountains (
    id         SERIAL     PRIMARY KEY,
    name       TEXT       NOT NULL UNIQUE,
    latitude   NUMERIC    NOT NULL,
    longitude  NUMERIC    NOT NULL,
    elevation  INTEGER    NOT NULL,
    created_at TIMESTAMP  NOT NULL DEFAULT NOW()
);
