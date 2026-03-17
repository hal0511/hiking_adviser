
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select data_type
from "mountain_db"."out"."out_mountain_summary"
where data_type is null



  
  
      
    ) dbt_internal_test