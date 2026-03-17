
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  -- =============================================================================
-- transform/dbt_project/tests/test_out_mountain_summary_no_duplicates.sql
--
-- ダッシュボードが参照するout層の重複チェック。
-- 地図上に同じ山・同じ日のピンが2本立つのを防ぐ。
-- =============================================================================

SELECT
    mountain_name,
    date,
    COUNT(*) AS duplicate_count
FROM "mountain_db"."out"."out_mountain_summary"
GROUP BY
    mountain_name,
    date
HAVING COUNT(*) > 1
  
  
      
    ) dbt_internal_test