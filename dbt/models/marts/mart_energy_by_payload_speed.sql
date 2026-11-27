-- How payload and cruise speed move energy per km: the margin a dispatcher spends before the aircraft leaves.
select
    payload_g, programmed_speed_ms,
    count(*)                              as flights,
    round(median(wh_per_km), 2)           as median_wh_per_km,
    round(median(wh_per_min), 3)          as median_wh_per_min,
    round(avg(mean_airflow_ms), 2)        as mean_airflow_ms
from {{ ref('fct_delivery_flight_energy') }}
group by all
