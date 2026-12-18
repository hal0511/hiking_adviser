/*
    山マスターに山を追加 or 座標・標高を更新する
    - id, created_at は自動でつくので入れなくてok
    - 値は psycopg2.extras.execute_values で %s に入る。順番は postgres.TABLE_COLUMNS['mountains'] と合わせる
    - 学習版では raw は insert-only (履歴を残す) にしていたが、
      こちらはダッシュボードが name UNIQUE を前提にしているので upsert にしている
*/
INSERT INTO raw.mountains (
    name, latitude, longitude, elevation
)
VALUES %s
ON CONFLICT (name) DO UPDATE SET
    latitude  = EXCLUDED.latitude,
    longitude = EXCLUDED.longitude,
    elevation = EXCLUDED.elevation;
