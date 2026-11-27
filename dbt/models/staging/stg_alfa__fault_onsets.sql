-- First moment the failure_status topic reports a fault. Some flights carry more than one channel
-- (e.g. rudder and aileron); the earliest onset is the one a monitor has to beat.
select
    flight_id,
    min(t_s)                                   as onset_s,
    listagg(distinct fault_channel, ',')       as fault_channels
from {{ source('raw', 'alfa_fault_status') }}
where status <> 0
group by flight_id
