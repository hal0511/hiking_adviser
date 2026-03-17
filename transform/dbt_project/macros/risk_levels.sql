-- =============================================================================
-- transform/dbt_project/macros/risk_levels.sql
--
-- リスクレベルの判定ロジックをマクロとして定義する。
--
-- マクロとは:
--   Jinja2テンプレートで書いた「SQLの関数」。
--   同じロジックを複数のモデルで使いたいときにコピペを防ぐ。
--   引数を渡せるので、カラム名だけ変えて再利用できる。
--
-- Jinja2とは:
--   Pythonで広く使われるテンプレートエンジン。
--   {{ var }} で変数を展開、{% block %} で制御構文を書く。
--   dbtはJinja2をSQLに組み込んで使う。
-- =============================================================================

{# 
  表層雪崩リスク判定マクロ
  引数:
    snowfall_72h    : 直近72時間の累積降雪量(cm)
    days_below_zero : 直近N日間の0℃以下の連続日数
#}
{% macro surface_avalanche_risk(snowfall_72h, days_below_zero) %}
CASE
    WHEN {{ snowfall_72h }} >= 30
     AND {{ days_below_zero }} >= 3 THEN 'HIGH'
    WHEN {{ snowfall_72h }} >= 15   THEN 'MEDIUM'
    ELSE 'LOW'
END
{% endmacro %}


{#
  全層雪崩リスク判定マクロ
  引数:
    temp_rise_24h  : 24時間の気温上昇幅(℃)
    windspeed_max  : 最大風速(m/s)
#}
{% macro full_depth_avalanche_risk(temp_rise_24h, windspeed_max) %}
CASE
    WHEN {{ temp_rise_24h }} > 3
     AND {{ windspeed_max }} > 10 THEN 'HIGH'
    WHEN {{ temp_rise_24h }} > 3  THEN 'MEDIUM'
    ELSE 'LOW'
END
{% endmacro %}


{#
  風速による登山可否判定マクロ
  引数:
    windspeed_max: 最大風速(m/s)
#}
{% macro wind_safety_level(windspeed_max) %}
CASE
    WHEN {{ windspeed_max }} >= 15 THEN '中止推奨'
    WHEN {{ windspeed_max }} >= 10 THEN '要注意'
    ELSE '問題なし'
END
{% endmacro %}