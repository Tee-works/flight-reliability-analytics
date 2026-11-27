-- One row per labelled flight: did the monitor alarm, and when, relative to the injected fault?
--   detected       alarm at or after onset, within 30 s
--   early_alarm    alarm before the fault existed (a false alarm on a faulty flight)
--   false_alarm    any alarm on a flight with no fault
select
    d.flight_id, d.fault_type, d.emergency_trajectory, d.onset_s, d.seconds_logged_after_onset,
    a.alarm_s,
    a.alarm_s - d.onset_s                                                     as detection_delay_s,
    coalesce(d.fault_type <> 'none' and a.alarm_s >= d.onset_s and a.alarm_s <= d.onset_s + 30, false) as detected,
    coalesce(d.fault_type <> 'none' and a.alarm_s < d.onset_s, false)                            as early_alarm,
    coalesce(d.fault_type =  'none' and a.alarm_s is not null, false)                            as false_alarm
from {{ ref('dim_flight') }} d
left join {{ source('raw', 'detector_alarms') }} a using (flight_id)
where d.fault_type <> 'unlabelled'
