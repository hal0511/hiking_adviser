/*
    天気データテーブル (1山 x 1時刻 = 1レコード)
    - fetcher.weather の HOURLY_DATA を変えたらここも変える
    - UK は (mountain_name, forecast_time)
        同じ山・同じ時刻は最新の予報で上書きする (upsert)
    - 天気の値は Open-Meteo が null を返すことがある (過去日の降水確率など) ので NULL 許容
*/
CREATE TABLE IF NOT EXISTS raw.weather_forecast (
    id                        SERIAL     PRIMARY KEY,
    mountain_name             TEXT       NOT NULL,
    latitude                  NUMERIC    NOT NULL,
    longitude                 NUMERIC    NOT NULL,
    elevation                 INTEGER,
    forecast_time             TIMESTAMP  NOT NULL,

    /* HOURLY_DATA */
    temperature_2m            NUMERIC,
    precipitation             NUMERIC,
    precipitation_probability NUMERIC,
    snowfall                  NUMERIC,
    snow_depth                NUMERIC,
    windspeed_10m             NUMERIC,
    winddirection_10m         NUMERIC,
    weathercode               INTEGER,
    cloudcover_low            NUMERIC,
    cloudcover_mid            NUMERIC,
    cloudcover_high           NUMERIC,

    fetched_at                TIMESTAMP  NOT NULL,
    UNIQUE (mountain_name, forecast_time)
);
