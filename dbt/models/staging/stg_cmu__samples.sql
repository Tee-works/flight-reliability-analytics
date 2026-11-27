select
    flight, time as t_s, wind_speed as wind_speed_ms, wind_angle as wind_angle_deg,
    battery_voltage as voltage_v, battery_current as current_a,
    position_x as lon, position_y as lat, position_z as alt_m,
    velocity_x, velocity_y, velocity_z
from {{ source('raw', 'cmu_flight_samples') }}
