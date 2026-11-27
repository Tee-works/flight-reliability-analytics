-- One row per flight: what failed, when, how long the log runs after it, and whether the sensors were healthy.
with log_span as (
    select flight_id, min(t_s) as first_s, max(t_s) as last_s from {{ ref('stg_alfa__nav_errors') }} group by all
),
pitot as (
    -- The pitot airspeed sensor reads 0 for the whole flight on many logs. A monitor must not depend on it.
    select flight_id, max(abs(airspeed_measured)) < 0.5 as pitot_dead
    from {{ ref('stg_alfa__airspeed') }} group by all
)
select
    f.flight_id, f.recorded_at, f.fault_type, f.emergency_trajectory, f.has_ground_truth,
    o.onset_s, o.fault_channels,
    round(l.last_s - l.first_s, 1)                       as log_seconds,
    round(l.last_s - o.onset_s, 1)                       as seconds_logged_after_onset,
    coalesce(p.pitot_dead, true)                         as pitot_dead
from {{ ref('stg_alfa__flights') }} f
join log_span l using (flight_id)
left join {{ ref('stg_alfa__fault_onsets') }} o using (flight_id)
left join pitot p using (flight_id)
