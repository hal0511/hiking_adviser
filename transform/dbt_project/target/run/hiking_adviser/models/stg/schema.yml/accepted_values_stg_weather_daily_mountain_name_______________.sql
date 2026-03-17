
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    

with all_values as (

    select
        mountain_name as value_field,
        count(*) as n_records

    from "mountain_db"."stg"."stg_weather_daily"
    group by mountain_name

)

select *
from all_values
where value_field not in (
    '赤岳','硫黄岳','天狗岳','蓼科山','編笠山'
)



  
  
      
    ) dbt_internal_test