select flight_id, t_s, airspeed, groundspeed, heading, throttle, altitude, climb
from {{ source('raw', 'alfa_vfr_hud') }}
