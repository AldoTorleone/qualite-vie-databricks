-- La France compte un peu moins de 35 000 communes (métropole et DROM).
-- Un nombre très différent signale un filtre faux ou un mauvais fichier source,
-- par exemple un autre millésime ou l'oubli du filtre sur le type.
with total as (
    select count(*) as nb_communes
    from {{ ref('stg_communes') }}
)

select nb_communes
from total
where nb_communes not between 34000 and 36000
