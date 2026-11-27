select
    hub_rank, lat, lon, state, new_facilities_covered, cumulative_facilities_covered,
    round(cumulative_facilities_covered / total_facilities, 3) as cumulative_share
from {{ source('raw', 'hub_plan') }}
order by hub_rank
