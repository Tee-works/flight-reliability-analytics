select
    flight_id,
    recorded_at::timestamp_ntz                                   as recorded_at,
    segment,
    label,
    emergency_trajectory,
    has_ground_truth,
    case
        when label ilike '%engine%'                               then 'engine'
        when label ilike '%elevator%'                             then 'elevator'
        when label ilike '%rudder%' and label ilike '%aileron%'   then 'rudder_and_aileron'
        when label ilike '%aileron%'                              then 'aileron'
        when label ilike '%rudder%'                               then 'rudder'
        when label = 'no_failure'                                 then 'none'
        else 'unlabelled'
    end                                                          as fault_type
from {{ source('raw', 'alfa_flights') }}
