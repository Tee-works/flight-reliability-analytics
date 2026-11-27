select
    flight,
    speed                                    as programmed_speed_ms,
    payload                                  as payload_g,
    altitude                                 as programmed_altitude_m,
    to_date(date)                            as flight_date,
    route,
    route like 'R%'                          as is_delivery_route     -- A1-A3 are ground tests, H is hover
from {{ source('raw', 'cmu_flight_parameters') }}
