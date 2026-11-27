-- One row per flight per half second, every signal aligned. The 20 Hz topics are averaged into the bin;
-- vfr_hud (~2.5 Hz) is carried forward from its latest sample with an ASOF join.
{% set bin = var('bin_seconds') %}
with att as (
    select flight_id, floor(t_s / {{ bin }}) * {{ bin }} as bin_s, axis,
           avg(commanded) as commanded, avg(tracking_error) as err
    from {{ ref('stg_alfa__attitude_tracking') }}
    group by all
),
att_wide as (
    select flight_id, bin_s,
           max(iff(axis = 'roll',  commanded, null)) as roll_cmd,
           max(iff(axis = 'roll',  err, null))       as roll_err,
           max(iff(axis = 'pitch', commanded, null)) as pitch_cmd,
           max(iff(axis = 'pitch', err, null))       as pitch_err,
           max(iff(axis = 'yaw',   err, null))       as yaw_err
    from att group by all
),
nav as (
    select flight_id, floor(t_s / {{ bin }}) * {{ bin }} as bin_s,
           avg(alt_error) as alt_err, avg(xtrack_error) as xtrack_err
    from {{ ref('stg_alfa__nav_errors') }} group by all
)
select a.flight_id, a.bin_s,
       a.roll_cmd, a.roll_err, a.pitch_cmd, a.pitch_err, a.yaw_err,
       n.alt_err, n.xtrack_err,
       h.climb, h.groundspeed
from att_wide a
join nav n using (flight_id, bin_s)
asof join {{ ref('stg_alfa__vfr_hud') }} h
    match_condition (a.bin_s >= h.t_s)
    on a.flight_id = h.flight_id
where a.bin_s >= {{ var('warmup_seconds') }}
