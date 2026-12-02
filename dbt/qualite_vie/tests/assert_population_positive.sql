-- Une population négative signale une erreur de lecture ou de typage.
-- Un test dbt échoue s'il renvoie au moins une ligne.
select code_insee, nom, population
from {{ ref('stg_communes') }}
where population < 0
