-- Référentiel des communes : la table pivot du projet.
-- Toutes les autres sources sont jointes à cette table par code_insee.
--
-- On ne garde que les communes actuelles de métropole et des DROM :
-- les collectivités d'outre-mer (zone « com ») ne sont pas couvertes par la
-- plupart des sources INSEE, et les communes déléguées ou associées n'existent
-- plus comme communes à part entière.

select
    code                        as code_insee,
    nom,
    departement                 as code_departement,
    region                      as code_region,
    zone,
    cast(population as int)     as population,
    codesPostaux                as codes_postaux,
    {{ var('millesime_cog') }}  as millesime_cog,
    _ingested_at
from {{ source('bronze', 'communes') }}
where type = 'commune-actuelle'
  and zone in ('metro', 'drom')
