-- Indicateurs d'accès aux services, une ligne par commune (34 875 communes).
--
-- Toutes les communes du référentiel sont présentes, même sans équipement :
-- jointure à gauche depuis stg_communes, et 0 équipement quand la BPE n'en a pas.
-- Les ratios sont vides quand la population vaut 0 (quelques communes « mortes
-- pour la France » de la Meuse, par exemple).
--
-- Codes de la nomenclature BPE 2025 utilisés (INSEE) :
--   B201 supérette, B202 épicerie, B207 boulangerie-pâtisserie,
--   C107 école maternelle, C108 école primaire, C109 école élémentaire,
--   D265 médecin généraliste, D307 pharmacie. Domaine B = commerces.

with communes as (
    select * from {{ ref('stg_communes') }}
),

equipements as (
    select
        code_insee,
        count(*)                                                             as nb_equipements,
        count(distinct type_equipement)                                      as nb_types_equipements,
        sum(case when domaine = 'B' then 1 else 0 end)                       as nb_commerces,
        sum(case when type_equipement = 'D265' then 1 else 0 end)            as nb_medecins_generalistes,
        sum(case when type_equipement = 'D307' then 1 else 0 end)            as nb_pharmacies,
        max(case when type_equipement = 'B207' then 1 else 0 end)            as a_boulangerie,
        max(case when type_equipement in ('B201', 'B202') then 1 else 0 end) as a_epicerie,
        max(case when type_equipement in ('C107', 'C108', 'C109') then 1 else 0 end) as a_ecole,
        max(case when type_equipement = 'D265' then 1 else 0 end)            as a_medecin,
        max(case when type_equipement = 'D307' then 1 else 0 end)            as a_pharmacie
    from {{ ref('stg_bpe') }}
    where code_insee is not null
    group by code_insee
),

indicateurs as (
    select
        c.code_insee,
        c.nom,
        c.code_departement,
        c.code_region,
        c.zone,
        c.population,
        coalesce(e.nb_equipements, 0)           as nb_equipements,
        coalesce(e.nb_types_equipements, 0)     as nb_types_equipements,
        coalesce(e.nb_commerces, 0)             as nb_commerces,
        coalesce(e.nb_medecins_generalistes, 0) as nb_medecins_generalistes,
        coalesce(e.nb_pharmacies, 0)            as nb_pharmacies,
        coalesce(e.a_boulangerie, 0) + coalesce(e.a_epicerie, 0) + coalesce(e.a_ecole, 0)
            + coalesce(e.a_medecin, 0) + coalesce(e.a_pharmacie, 0)
                                                as services_essentiels,
        round(1000 * coalesce(e.nb_equipements, 0) / nullif(c.population, 0), 2)
                                                as equipements_pour_1000_hab,
        round(1000 * coalesce(e.nb_commerces, 0) / nullif(c.population, 0), 2)
                                                as commerces_pour_1000_hab,
        round(10000 * coalesce(e.nb_medecins_generalistes, 0) / nullif(c.population, 0), 2)
                                                as medecins_generalistes_pour_10000_hab
    from communes c
    left join equipements e on e.code_insee = c.code_insee
),

-- Poids du score, lus dans le seed poids_score (un poids par critère)
poids as (
    select
        max(case when critere = 'services_essentiels' then poids end)                  as p_services,
        max(case when critere = 'nb_types_equipements' then poids end)                 as p_diversite,
        max(case when critere = 'medecins_generalistes_pour_10000_hab' then poids end) as p_medecins
    from {{ ref('poids_score') }}
),

-- Rang centile de chaque critère : 0 pour la plus petite valeur, 1 pour la plus grande.
-- Un rang plutôt qu'une valeur brute : une valeur extrême (Paris) n'écrase pas les autres.
rangs as (
    select
        i.*,
        percent_rank() over (order by i.services_essentiels)                               as rc_services,
        percent_rank() over (order by i.nb_types_equipements)                              as rc_diversite,
        percent_rank() over (order by coalesce(i.medecins_generalistes_pour_10000_hab, 0)) as rc_medecins
    from indicateurs i
),

scores as (
    select
        r.*,
        round(
            100 * (p.p_services * r.rc_services + p.p_diversite * r.rc_diversite + p.p_medecins * r.rc_medecins)
                / (p.p_services + p.p_diversite + p.p_medecins),
            1
        ) as score_services
    from rangs r
    cross join poids p
)

select
    code_insee,
    nom,
    code_departement,
    code_region,
    zone,
    population,
    score_services,
    rank() over (partition by code_departement order by score_services desc) as rang_departement,
    services_essentiels,
    nb_types_equipements,
    medecins_generalistes_pour_10000_hab,
    equipements_pour_1000_hab,
    commerces_pour_1000_hab,
    nb_equipements,
    nb_commerces,
    nb_medecins_generalistes,
    nb_pharmacies
from scores
