
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select latitude
from "mountain_db"."out"."out_mountain_summary"
where latitude is null



  
  
      
    ) dbt_internal_test