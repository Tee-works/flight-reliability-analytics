-- One row per CMU delivery flight (routes R1-R7): energy drawn from the battery, distance flown, and conditions.
-- Energy = sum of voltage x current x time step; distance = sum of haversine steps between GPS fixes.
with s as (
    select *,
        t_s - lag(t_s) over (partition by flight order by t_s)                             as dt_s,
        haversine(lag(lat) over (partition by flight order by t_s),
                  lag(lon) over (partition by flight order by t_s), lat, lon)               as step_km
    from {{ ref('stg_cmu__samples') }}
),
per_flight as (
    select flight,
        sum(voltage_v * current_a * coalesce(dt_s, 0)) / 3600                              as energy_wh,
        sum(coalesce(step_km, 0))                                                          as distance_km,
        max(t_s)                                                                           as duration_s,
        avg(wind_speed_ms)                                                                 as mean_airflow_ms,
        min(voltage_v)                                                                     as min_voltage_v,
        max(current_a)                                                                     as peak_current_a
    from s group by flight
)
select
    f.flight, f.flight_date, f.route, f.payload_g, f.programmed_speed_ms, f.programmed_altitude_m,
    round(p.energy_wh, 3)                                       as energy_wh,
    round(p.distance_km, 3)                                     as distance_km,
    round(p.duration_s, 1)                                      as duration_s,
    round(div0(p.energy_wh, p.distance_km), 2)                  as wh_per_km,
    round(div0(p.energy_wh, p.duration_s / 60), 3)              as wh_per_min,
    round(p.mean_airflow_ms, 2)                                 as mean_airflow_ms,
    round(p.min_voltage_v, 2)                                   as min_voltage_v,
    round(p.peak_current_a, 1)                                  as peak_current_a
from per_flight p
join {{ ref('stg_cmu__flights') }} f using (flight)
where f.is_delivery_route and p.distance_km > 0.1
