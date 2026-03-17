
    
    

with all_values as (

    select
        data_type as value_field,
        count(*) as n_records

    from "mountain_db"."out"."out_mountain_summary"
    group by data_type

)

select *
from all_values
where value_field not in (
    '予報','実績'
)


