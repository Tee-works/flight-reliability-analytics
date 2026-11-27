-- The label must never be 1 before the injected fault: that would leak the answer into training.
select * from {{ ref('fct_flight_telemetry') }}
where fault_active = 1 and (onset_s is null or bin_s < onset_s)
