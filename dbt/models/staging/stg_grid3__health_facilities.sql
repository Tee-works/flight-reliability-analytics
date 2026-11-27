-- Keep points that sit inside Nigeria's bounding box; GRID3's own flags are carried through, not hidden.
select
    unique_id                                       as facility_id,
    facility_name,
    state_standard                                  as state,
    lga_standard                                    as lga,
    facility_level,
    facility_type,
    facility_ownership,
    functional,
    latitude,
    longitude,
    flag_count,
    issues
from {{ source('raw', 'grid3_health_facilities') }}
where latitude between 4.0 and 14.0
  and longitude between 2.5 and 15.0
