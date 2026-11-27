select
    fault_type,
    count(*)                                                    as flights,
    count_if(detected)                                          as detected,
    count_if(early_alarm)                                       as early_alarms,
    count_if(false_alarm)                                       as false_alarms,
    round(div0(count_if(detected), count_if(fault_type <> 'none')), 3) as detection_rate,
    round(median(iff(detected, detection_delay_s, null)), 1)    as median_delay_s,
    round(min(iff(detected, detection_delay_s, null)), 1)       as fastest_delay_s
from {{ ref('fct_fault_detection') }}
group by fault_type
