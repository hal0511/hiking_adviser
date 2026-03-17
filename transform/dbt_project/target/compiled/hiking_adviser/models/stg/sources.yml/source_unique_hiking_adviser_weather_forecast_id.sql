
    
    

select
    id as unique_field,
    count(*) as n_records

from "mountain_db"."raw"."weather_forecast"
where id is not null
group by id
having count(*) > 1


