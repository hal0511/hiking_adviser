
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select temp_trend_label
from "mountain_db"."out"."out_mountain_summary"
where temp_trend_label is null



  
  
      
    ) dbt_internal_test