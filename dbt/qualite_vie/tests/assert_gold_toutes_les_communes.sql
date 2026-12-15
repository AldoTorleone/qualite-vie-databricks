-- Le gold doit contenir exactement une ligne par commune du référentiel :
-- une commune perdue disparaîtrait de la carte sans que personne ne le voie.
with compte as (
    select
        (select count(*) from {{ ref('indicateurs_commune') }}) as lignes_gold,
        (select count(*) from {{ ref('stg_communes') }})        as communes
)

select lignes_gold, communes
from compte
where lignes_gold <> communes
