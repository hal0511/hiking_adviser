-- =============================================================================
-- transform/dbt_project/models/out/out_avalanche_risk.sql
--
-- stg_weather_dailyをベースに雪崩リスクを計算するモデル。
-- out層の役割: ダッシュボード・LLMが直接使える形に整形する。
--
-- ここでref()を使うことで:
-- dbtが「out_avalanche_riskはstg_weather_dailyに依存する」と認識し、
-- stgを先に実行してからoutを実行する順序を自動で解決する。
-- =============================================================================

WITH stg AS (
    -- ref()でdbt管理のモデルを参照
    -- stg_weather_dailyが先に実行されることが保証される
    SELECT * FROM {{ ref('stg_weather_daily') }}
),

with_risk AS (
    SELECT
        mountain_name,
        latitude,
        longitude,
        elevation,
        date,
        temp_min,
        temp_max,
        temp_avg,
        temp_moving_avg_3d,
        temp_rise_24h,
        snowfall_daily,
        snowfall_72h,
        windspeed_max,
        days_below_zero_7d,

        -- マクロを呼び出す。
        -- macros/risk_levels.sqlで定義したJinja2マクロ。
        -- macro_name(arg1, arg2) の形式で呼び出す。
        -- dbt runの際にSQLに展開されて実行される。
        {{ surface_avalanche_risk('snowfall_72h', 'days_below_zero_7d') }}
            AS surface_avalanche_risk,

        {{ full_depth_avalanche_risk('temp_rise_24h', 'windspeed_max') }}
            AS full_depth_avalanche_risk,

        {{ wind_safety_level('windspeed_max') }}
            AS wind_safety_level

    FROM stg
),

-- 総合リスクレベルの計算
-- 3つのリスクのうち最も高いものを総合リスクとする
final AS (
    SELECT
        *,
        CASE
            WHEN surface_avalanche_risk  = 'HIGH'
              OR full_depth_avalanche_risk = 'HIGH'
              OR wind_safety_level         = '中止推奨' THEN 'HIGH'
            WHEN surface_avalanche_risk  = 'MEDIUM'
              OR full_depth_avalanche_risk = 'MEDIUM'
              OR wind_safety_level         = '要注意'   THEN 'MEDIUM'
            ELSE 'LOW'
        END AS overall_risk_level
    FROM with_risk
)

SELECT * FROM final