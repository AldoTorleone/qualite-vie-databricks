-- Équipements de la BPE 2025, une ligne par équipement, rattachés à leur commune 2026.
--
-- Minimisation des données (RGPD) : on ne garde ni nom, ni raison sociale, ni
-- adresse, ni coordonnées ; seulement ce qui sert aux indicateurs.
-- code_insee est vide si le code de la BPE ne correspond à aucune commune de
-- métropole ou des DROM (par exemple Saint-Martin ou Saint-Barthélemy) :
-- le test assert_bpe_codes_reconnus vérifie que ces cas restent rares.

select
    b.DEPCOM                     as code_commune_source,
    p.code_insee,
    p.motif                      as rattachement,
    b.DOM                        as domaine,
    b.SDOM                       as sous_domaine,
    b.TYPEQU                     as type_equipement,
    cast(b._millesime_cog as int) as millesime_cog_source,
    b._ingested_at
from {{ source('bronze', 'bpe') }} b
left join {{ ref('passage_codes_communes') }} p
    on p.code_source = b.DEPCOM
