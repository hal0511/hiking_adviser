
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select temp_avg
from "mountain_db"."stg"."stg_weather_daily"
where temp_avg is null



  
  
      
    ) dbt_internal_test