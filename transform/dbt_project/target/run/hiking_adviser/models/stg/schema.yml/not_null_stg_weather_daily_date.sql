
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select date
from "mountain_db"."stg"."stg_weather_daily"
where date is null



  
  
      
    ) dbt_internal_test