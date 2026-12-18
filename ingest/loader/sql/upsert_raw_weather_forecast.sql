/*
    天気データを追加 or 最新の予報で上書きする
    - 値は psycopg2.extras.execute_values で %s に入る。順番は postgres.TABLE_COLUMNS['weather_forecast'] と合わせる
    - DO NOTHING だと再取得しても新しいカラムが NULL のままになるので DO UPDATE
      天気予報は時間とともに更新されるので、上書きが正しい挙動
*/
INSERT INTO raw.weather_forecast (
    mountain_name, latitude, longitude, elevation,
    forecast_time,
    /* HOURLY_DATA */
    temperature_2m, precipitation, precipitation_probability,
    snowfall, snow_depth,
    windspeed_10m, winddirection_10m,
    weathercode,
    cloudcover_low, cloudcover_mid, cloudcover_high,
    fetched_at
)
VALUES %s
ON CONFLICT (mountain_name, forecast_time) DO UPDATE SET
    latitude                  = EXCLUDED.latitude,
    longitude                 = EXCLUDED.longitude,
    elevation                 = EXCLUDED.elevation,
    temperature_2m            = EXCLUDED.temperature_2m,
    precipitation             = EXCLUDED.precipitation,
    precipitation_probability = EXCLUDED.precipitation_probability,
    snowfall                  = EXCLUDED.snowfall,
    snow_depth                = EXCLUDED.snow_depth,
    windspeed_10m             = EXCLUDED.windspeed_10m,
    winddirection_10m         = EXCLUDED.winddirection_10m,
    weathercode               = EXCLUDED.weathercode,
    cloudcover_low            = EXCLUDED.cloudcover_low,
    cloudcover_mid            = EXCLUDED.cloudcover_mid,
    cloudcover_high           = EXCLUDED.cloudcover_high,
    fetched_at                = EXCLUDED.fetched_at;
