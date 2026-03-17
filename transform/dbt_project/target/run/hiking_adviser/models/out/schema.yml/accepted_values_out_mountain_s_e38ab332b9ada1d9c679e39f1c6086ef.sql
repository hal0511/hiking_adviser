
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    

with all_values as (

    select
        overall_risk_level as value_field,
        count(*) as n_records

    from "mountain_db"."out"."out_mountain_summary"
    group by overall_risk_level

)

select *
from all_values
where value_field not in (
    'HIGH','MEDIUM','LOW'
)



  
  
      
    ) dbt_internal_test