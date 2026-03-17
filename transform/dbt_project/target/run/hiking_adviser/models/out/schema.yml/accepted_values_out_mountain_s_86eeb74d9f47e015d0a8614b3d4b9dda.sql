
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    

with all_values as (

    select
        temp_trend_label as value_field,
        count(*) as n_records

    from "mountain_db"."out"."out_mountain_summary"
    group by temp_trend_label

)

select *
from all_values
where value_field not in (
    '急上昇','上昇','安定','低下','急低下'
)



  
  
      
    ) dbt_internal_test