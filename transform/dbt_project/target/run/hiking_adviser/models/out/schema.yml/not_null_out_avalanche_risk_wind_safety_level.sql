
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select wind_safety_level
from "mountain_db"."out"."out_avalanche_risk"
where wind_safety_level is null



  
  
      
    ) dbt_internal_test