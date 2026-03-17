
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  -- =============================================================================
-- transform/dbt_project/tests/test_stg_weather_daily_no_duplicates.sql
--
-- singular test（単体テスト）とは:
--   schema.ymlに書くgeneric testsと違い、
--   SQLファイルそのものがテストになる。
--
-- ルール: このSELECTが1行以上返したらテスト失敗。
--         0行ならテスト成功。
--
-- generic testsのuniqueは単一カラムしか検証できない。
-- 「mountain_name + dateの組み合わせが一意」のような
-- 複合条件はsingular testで書く。
-- =============================================================================

-- mountain_name + dateの組み合わせで重複しているレコードを探す。
-- GROUP BYしてCOUNT > 1のものが重複。
-- これが1行でも返ってきたらテスト失敗 = データに問題あり。

SELECT
    mountain_name,
    date,
    COUNT(*) AS duplicate_count
FROM "mountain_db"."stg"."stg_weather_daily"
GROUP BY
    mountain_name,
    date
HAVING COUNT(*) > 1
  
  
      
    ) dbt_internal_test