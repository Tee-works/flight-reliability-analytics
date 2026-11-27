-- Commanded vs measured attitude, ~20 Hz. Tracking error is what the aircraft did minus what the autopilot asked for.
{% set axes = ['roll', 'pitch', 'yaw'] %}
{% for axis in axes %}
select
    flight_id,
    t_s,
    '{{ axis }}'                                as axis,
    commanded,
    measured,
    {% if axis == 'yaw' %}
    mod(commanded - measured + 540, 360) - 180  as tracking_error   -- wrap heading error into -180..180
    {% else %}
    commanded - measured                        as tracking_error
    {% endif %}
from {{ source('raw', 'alfa_' ~ axis) }}
{% if not loop.last %}union all{% endif %}
{% endfor %}
