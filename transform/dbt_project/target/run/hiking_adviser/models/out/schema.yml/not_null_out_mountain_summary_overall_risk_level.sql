
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select overall_risk_level
from "mountain_db"."out"."out_mountain_summary"
where overall_risk_level is null



  
  
      
    ) dbt_internal_test