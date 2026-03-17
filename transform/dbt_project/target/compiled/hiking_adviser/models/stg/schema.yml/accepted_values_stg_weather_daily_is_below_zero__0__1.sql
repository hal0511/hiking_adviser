
    
    

with all_values as (

    select
        is_below_zero as value_field,
        count(*) as n_records

    from "mountain_db"."stg"."stg_weather_daily"
    group by is_below_zero

)

select *
from all_values
where value_field not in (
    '0','1'
)


