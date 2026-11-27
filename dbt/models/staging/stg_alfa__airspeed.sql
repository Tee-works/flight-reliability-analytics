select flight_id, t_s, commanded as airspeed_commanded, measured as airspeed_measured
from {{ source('raw', 'alfa_airspeed') }}
