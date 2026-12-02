# Modèles gold (à venir)

Une ligne par commune, construite à partir des modèles silver :

- `indicateurs_commune` : population, densité, équipements pour 1 000 habitants,
  prix médian au m², taux de délinquance, accès aux médecins…
- `score_commune` : chaque indicateur normalisé en rang centile (`percent_rank`),
  dans le bon sens (moins de délinquance = mieux), puis moyenne pondérée.
  Les poids viendront d'un *seed* dbt (`seeds/poids_criteres.csv`) pour être
  versionnés et documentés.
- rang de chaque commune dans son département (window function).
