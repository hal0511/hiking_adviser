
  create view "mountain_db"."stg"."stg_weather_daily__dbt_tmp"
    
    
  as (
    -- =============================================================================
-- transform/dbt_project/models/stg/stg_weather_daily.sql
--
-- raw.weather_forecastの1時間ごとデータを1日ごとに集約するモデル。
-- 気温・降雪・風速の日次サマリーと雪崩リスク計算用の特徴量を生成する。
-- =============================================================================

WITH source AS (
    SELECT * FROM "mountain_db"."raw"."weather_forecast"
),

daily_agg AS (
    SELECT
        mountain_name,
        latitude,
        longitude,
        elevation,
        DATE(forecast_time)        AS date,

        -- 気温集計
        MIN(temperature_2m)        AS temp_min,
        MAX(temperature_2m)        AS temp_max,
        AVG(temperature_2m)        AS temp_avg,

        -- 降雪集計 (cmに換算: Open-Meteoのsnowfallはcm単位)
        SUM(snowfall)              AS snowfall_daily,

        -- 風速集計
        MAX(windspeed_10m)         AS windspeed_max,

        -- 0℃以下フラグ (最低気温が0℃以下なら1)
        CASE WHEN MIN(temperature_2m) <= 0 THEN 1 ELSE 0 END AS is_below_zero

    FROM source
    GROUP BY
        mountain_name,
        latitude,
        longitude,
        elevation,
        DATE(forecast_time)
),

with_features AS (
    SELECT
        *,

        -- 3日移動平均気温
        AVG(temp_avg) OVER (
            PARTITION BY mountain_name
            ORDER BY date
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ) AS temp_moving_avg_3d,

        -- 前日比気温上昇幅 (全層雪崩リスク用)
        temp_avg - LAG(temp_avg) OVER (
            PARTITION BY mountain_name
            ORDER BY date
        ) AS temp_rise_24h,

        -- 72時間累計降雪量 (表層雪崩リスク用)
        SUM(snowfall_daily) OVER (
            PARTITION BY mountain_name
            ORDER BY date
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ) AS snowfall_72h,

        -- 直近7日間の0℃以下日数 (表層雪崩リスク用)
        SUM(is_below_zero) OVER (
            PARTITION BY mountain_name
            ORDER BY date
            ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
        ) AS days_below_zero_7d

    FROM daily_agg
)

SELECT
    mountain_name,
    latitude,
    longitude,
    elevation,
    date,
    temp_min,
    temp_max,
    ROUND(temp_avg::NUMERIC, 2)             AS temp_avg,
    ROUND(temp_moving_avg_3d::NUMERIC, 2)   AS temp_moving_avg_3d,
    ROUND(temp_rise_24h::NUMERIC, 2)        AS temp_rise_24h,
    snowfall_daily,
    snowfall_72h,
    windspeed_max,
    is_below_zero,
    days_below_zero_7d

FROM with_features
  );