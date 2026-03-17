
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    

with all_values as (

    select
        full_depth_avalanche_risk as value_field,
        count(*) as n_records

    from "mountain_db"."out"."out_avalanche_risk"
    group by full_depth_avalanche_risk

)

select *
from all_values
where value_field not in (
    'HIGH','MEDIUM','LOW'
)



  
  
      
    ) dbt_internal_test