
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select mountain_name
from "mountain_db"."out"."out_avalanche_risk"
where mountain_name is null



  
  
      
    ) dbt_internal_test