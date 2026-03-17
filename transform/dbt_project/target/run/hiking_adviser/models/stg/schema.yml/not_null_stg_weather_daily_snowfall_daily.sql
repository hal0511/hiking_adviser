
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select snowfall_daily
from "mountain_db"."stg"."stg_weather_daily"
where snowfall_daily is null



  
  
      
    ) dbt_internal_test