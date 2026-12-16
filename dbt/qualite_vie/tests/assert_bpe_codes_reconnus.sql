-- Au moins 99 % des équipements de la BPE doivent être rattachés à une commune 2026.
-- Les autres sont normalement dans des collectivités d'outre-mer hors du projet
-- (Saint-Martin, Saint-Barthélemy). Au-delà de 1 %, la conversion des codes est
-- probablement fausse (mauvais millésime, colonne renommée…).
with bilan as (
    select
        count(*) as equipements,
        sum(case when code_insee is null then 1 else 0 end) as non_rattaches
    from {{ ref('stg_bpe') }}
)

select equipements, non_rattaches
from bilan
where non_rattaches > 0.01 * equipements
