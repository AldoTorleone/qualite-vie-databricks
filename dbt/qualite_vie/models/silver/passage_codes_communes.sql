-- Table de passage : code commune utilisé par une source -> code de la commune 2026.
--
-- Les sources ne codent pas toujours les communes comme notre référentiel :
--   - la BPE 2025 est en géographie 2025 : une commune qui a fusionné au
--     1er janvier 2026 y garde son ancien code ;
--   - Paris, Lyon et Marseille y sont découpées en arrondissements.
-- Le référentiel Etalab contient tout ce qu'il faut pour convertir : les anciens
-- codes de chaque commune, le chef-lieu des communes déléguées, et la commune de
-- chaque arrondissement. Si un code a plusieurs correspondances, la plus directe
-- l'emporte (colonne priorite).

with bronze as (
    select * from {{ source('bronze', 'communes') }}
),

cibles as (
    select code_insee from {{ ref('stg_communes') }}
),

anciens_codes as (
    select code, explode(anciensCodes) as ancien_code
    from bronze
    where type = 'commune-actuelle' and anciensCodes is not null
),

correspondances as (
    -- 1. Une commune actuelle garde son propre code
    select code_insee as code_source, code_insee, 'commune actuelle' as motif, 1 as priorite
    from cibles

    union all
    -- 2. Arrondissement de Paris, Lyon ou Marseille -> sa commune
    select code, commune, 'arrondissement municipal', 2
    from bronze
    where type = 'arrondissement-municipal'

    union all
    -- 3. Ancien code d'une commune fusionnée -> la commune actuelle
    select ancien_code, code, 'ancien code', 3
    from anciens_codes

    union all
    -- 4. Commune déléguée ou associée -> la commune dont elle dépend
    select code, chefLieu, 'commune déléguée ou associée', 4
    from bronze
    where type in ('commune-deleguee', 'commune-associee')
),

classees as (
    select
        c.*,
        row_number() over (partition by c.code_source order by c.priorite) as rang
    from correspondances c
    inner join cibles on cibles.code_insee = c.code_insee   -- seulement vers une commune 2026
)

select code_source, code_insee, motif
from classees
where rang = 1
