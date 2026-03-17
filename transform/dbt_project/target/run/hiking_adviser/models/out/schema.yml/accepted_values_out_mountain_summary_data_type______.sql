
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    

with all_values as (

    select
        data_type as value_field,
        count(*) as n_records

    from "mountain_db"."out"."out_mountain_summary"
    group by data_type

)

select *
from all_values
where value_field not in (
    '予報','実績'
)



  
  
      
    ) dbt_internal_test