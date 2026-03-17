
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    

with all_values as (

    select
        wind_safety_level as value_field,
        count(*) as n_records

    from "mountain_db"."out"."out_avalanche_risk"
    group by wind_safety_level

)

select *
from all_values
where value_field not in (
    '中止推奨','要注意','問題なし'
)



  
  
      
    ) dbt_internal_test