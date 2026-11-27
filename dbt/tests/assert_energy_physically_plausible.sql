-- A Matrice 100 package flight draws tens of Wh; anything outside 1-200 Wh means a units or join bug.
select * from {{ ref('fct_delivery_flight_energy') }} where energy_wh not between 1 and 200
