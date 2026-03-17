
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  -- =============================================================================
-- transform/dbt_project/tests/test_stg_weather_daily_temp_range.sql
--
-- 「最低気温 <= 最高気温」の整合性チェック。
-- これはgeneric testsでは書けない（2カラム間の比較のため）。
--
-- APIのバグやデータ欠損で逆転が起きることがある。
-- 逆転したデータがout層まで流れると雪崩リスクの計算が狂う。
-- =============================================================================

SELECT
    mountain_name,
    date,
    temp_min,
    temp_max
FROM "mountain_db"."stg"."stg_weather_daily"
WHERE temp_min > temp_max  -- 最低気温が最高気温を上回ったら異常
  
  
      
    ) dbt_internal_test