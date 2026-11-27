-- Every health facility, with the nearest planned hub site and whether it falls inside the delivery radius.
with plan as (select * from {{ source('raw', 'hub_plan') }})
select
    f.facility_id, f.facility_name, f.state, f.lga, f.facility_level, f.facility_ownership,
    f.latitude, f.longitude, f.flag_count,
    p.hub_rank                                                  as nearest_hub_rank,
    round(haversine(f.latitude, f.longitude, p.lat, p.lon), 1)  as km_to_nearest_hub,
    km_to_nearest_hub <= {{ var('hub_radius_km') }}             as covered
from {{ ref('stg_grid3__health_facilities') }} f
left join plan p
qualify row_number() over (partition by f.facility_id order by haversine(f.latitude, f.longitude, p.lat, p.lon)) = 1
