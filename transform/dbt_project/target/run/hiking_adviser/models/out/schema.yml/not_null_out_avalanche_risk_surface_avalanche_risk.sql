
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select surface_avalanche_risk
from "mountain_db"."out"."out_avalanche_risk"
where surface_avalanche_risk is null



  
  
      
    ) dbt_internal_test