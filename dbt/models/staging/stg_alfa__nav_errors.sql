select flight_id, t_s, alt_error, aspd_error, xtrack_error, wp_dist
from {{ source('raw', 'alfa_nav_errors') }}
