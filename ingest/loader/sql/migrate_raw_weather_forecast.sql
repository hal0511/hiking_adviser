/*
    既存テーブルへのカラム追加 (冪等)
    - CREATE TABLE IF NOT EXISTS は、テーブルが既にあると新しいカラムを追加してくれない
    - 古いバージョンで作ったDBボリュームを壊さずにスキーマを進化させるため
      ALTER TABLE ... ADD COLUMN IF NOT EXISTS で後から足す
    - HOURLY_DATA に項目を足したら、ここにも1行足す
*/
ALTER TABLE raw.weather_forecast ADD COLUMN IF NOT EXISTS winddirection_10m         NUMERIC;
ALTER TABLE raw.weather_forecast ADD COLUMN IF NOT EXISTS precipitation_probability NUMERIC;
ALTER TABLE raw.weather_forecast ADD COLUMN IF NOT EXISTS cloudcover_low            NUMERIC;
ALTER TABLE raw.weather_forecast ADD COLUMN IF NOT EXISTS cloudcover_mid            NUMERIC;
ALTER TABLE raw.weather_forecast ADD COLUMN IF NOT EXISTS cloudcover_high           NUMERIC;
