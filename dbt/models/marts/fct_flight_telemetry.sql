-- Shared model: half-second telemetry with 2-second rolling means and 2-second changes, the features
-- the detector and the dashboards both read. Label = 1 once the injected fault is active.
{% set cols = ['roll_err', 'pitch_err', 'yaw_err', 'alt_err', 'xtrack_err', 'climb', 'groundspeed', 'roll_cmd', 'pitch_cmd'] %}
with t as (
    select *, abs(roll_err) as roll_err_abs, abs(pitch_err) as pitch_err_abs, abs(yaw_err) as yaw_err_abs
    from {{ ref('int_alfa__telemetry_half_second') }}
)
select
    t.flight_id, t.bin_s,
    {% for c in cols %}
    t.{{ c }},
    avg(t.{{ c }}) over (partition by t.flight_id order by t.bin_s rows between 3 preceding and current row) as {{ c }}_m2s,
    coalesce(t.{{ c }} - lag(t.{{ c }}, 4) over (partition by t.flight_id order by t.bin_s), 0)          as {{ c }}_d2s,
    {% endfor %}
    t.roll_err_abs,
    t.pitch_err_abs,
    t.yaw_err_abs,
    f.fault_type,
    o.onset_s,
    iff(o.onset_s is not null and t.bin_s >= o.onset_s, 1, 0) as fault_active
from t
join {{ ref('stg_alfa__flights') }} f using (flight_id)
left join {{ ref('stg_alfa__fault_onsets') }} o using (flight_id)
where f.fault_type <> 'unlabelled'
