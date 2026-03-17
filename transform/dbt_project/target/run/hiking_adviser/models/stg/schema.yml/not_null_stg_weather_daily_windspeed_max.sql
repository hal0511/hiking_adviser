
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select windspeed_max
from "mountain_db"."stg"."stg_weather_daily"
where windspeed_max is null



  
  
      
    ) dbt_internal_test