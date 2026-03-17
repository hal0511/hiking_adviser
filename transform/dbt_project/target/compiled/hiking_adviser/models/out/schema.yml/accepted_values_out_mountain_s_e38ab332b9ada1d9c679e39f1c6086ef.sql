
    
    

with all_values as (

    select
        overall_risk_level as value_field,
        count(*) as n_records

    from "mountain_db"."out"."out_mountain_summary"
    group by overall_risk_level

)

select *
from all_values
where value_field not in (
    'HIGH','MEDIUM','LOW'
)


