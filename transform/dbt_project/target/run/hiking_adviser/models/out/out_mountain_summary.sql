
  
    

  create  table "mountain_db"."out"."out_mountain_summary__dbt_tmp"
  
  
    as
  
  (
    -- =============================================================================
-- transform/dbt_project/models/out/out_mountain_summary.sql
--
-- ダッシュボードの地図表示とLLMへのコンテキスト入力用の最終サマリー。
-- out_avalanche_riskに天気の読みやすいラベルを追加したモデル。
-- =============================================================================

WITH risk AS (
    SELECT * FROM "mountain_db"."out"."out_avalanche_risk"
),

final AS (
    SELECT
        mountain_name,
        latitude,
        longitude,
        elevation,
        date,

        -- 気温サマリー
        ROUND(temp_min::numeric, 1)            AS temp_min,
        ROUND(temp_max::numeric, 1)            AS temp_max,
        ROUND(temp_avg::numeric, 1)            AS temp_avg,
        ROUND(temp_moving_avg_3d::numeric, 1)  AS temp_moving_avg_3d,
        ROUND(temp_rise_24h::numeric, 1)       AS temp_rise_24h,

        -- 降雪・風速
        ROUND(snowfall_daily::numeric, 1)      AS snowfall_daily,
        ROUND(snowfall_72h::numeric, 1)        AS snowfall_72h,
        ROUND(windspeed_max::numeric, 1)       AS windspeed_max,
        days_below_zero_7d,

        -- リスクレベル
        surface_avalanche_risk,
        full_depth_avalanche_risk,
        wind_safety_level,
        overall_risk_level,

        -- LLM用の気温トレンドラベル
        -- 数値を自然言語に変換しておくことで、LLMへ渡すコンテキストが読みやすくなる
        CASE
            WHEN temp_rise_24h >  3 THEN '急上昇'
            WHEN temp_rise_24h >  1 THEN '上昇'
            WHEN temp_rise_24h < -3 THEN '急低下'
            WHEN temp_rise_24h < -1 THEN '低下'
            ELSE '安定'
        END AS temp_trend_label,

        -- 今日かどうかのフラグ（ダッシュボードで「今日」を強調表示するため）
        CASE WHEN date = CURRENT_DATE THEN true ELSE false END AS is_today,

        -- 予報か過去データかのフラグ
        CASE WHEN date >= CURRENT_DATE THEN '予報' ELSE '実績' END AS data_type

    FROM risk
)

SELECT * FROM final
ORDER BY mountain_name, date
  );
  