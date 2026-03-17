
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  -- =============================================================================
-- transform/dbt_project/tests/test_out_avalanche_risk_consistency.sql
--
-- リスクレベルの整合性チェック。
-- ビジネスロジックの検証 = 「wind_safety_levelが中止推奨なら
-- overall_risk_levelはHIGHのはず」というルールを検証する。
--
-- これはaccepted_valuesでは書けない。
-- 「AのときBであること」という条件間の整合性はsingular testの出番。
-- =============================================================================

SELECT
    mountain_name,
    date,
    wind_safety_level,
    overall_risk_level
FROM "mountain_db"."out"."out_avalanche_risk"
WHERE
    -- 中止推奨なのにHIGHじゃない = ロジックのバグ
    (wind_safety_level = '中止推奨' AND overall_risk_level != 'HIGH')
  
  
      
    ) dbt_internal_test