
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select is_below_zero
from "mountain_db"."stg"."stg_weather_daily"
where is_below_zero is null



  
  
      
    ) dbt_internal_test