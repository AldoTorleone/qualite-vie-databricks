# Sources de données du MVP

Toutes les sources sont des données publiques ouvertes. Chaque fichier
téléchargé est déposé dans le Volume, dans le dossier de sa source :
`/Volumes/qualite_vie/bronze/fichiers_bruts/<dossier>/`.

## Téléchargement automatique ou manuel ?

Sur la Free Edition, les notebooks n'accèdent qu'à certains domaines Internet,
et la liste n'est pas publiée. Le notebook `00_test_acces_sources` teste chaque
domaine utilisé ici :

- **source joignable** : le notebook bronze télécharge lui-même le fichier.
  C'est la meilleure option, car tout le pipeline se rejoue sans intervention.
- **source bloquée** : on télécharge le fichier une fois depuis son ordinateur
  et on le dépose dans le Volume. Le notebook bronze lit alors ce fichier. C'est
  une pratique courante en entreprise : une « zone de dépôt » alimentée à la
  main ou par un outil externe, que le pipeline prend en charge ensuite.

Dans les deux cas, le fichier brut reste dans le Volume : on peut toujours
réingérer sans retélécharger.

| Dossier | Source | Producteur | Format | Maille | Licence | Statut |
|---|---|---|---|---|---|---|
| `communes` | Liste des communes au 1er janvier 2026, population, codes postaux | Etalab, d'après le COG INSEE | JSON | commune | Licence Ouverte 2.0 | notebook 01 |
| `bpe` | Base permanente des équipements 2025 et nomenclature des types | INSEE | Parquet, CSV | équipement (code commune) | Licence Ouverte 2.0 | notebook 02 |
| `dvf` | Demandes de valeurs foncières | DGFiP | CSV | transaction | Licence Ouverte 2.0 | à faire |
| `delinquance` | Bases statistiques communales de la délinquance enregistrée | SSMSI (ministère de l'Intérieur) | CSV | commune, année, indicateur | Licence Ouverte 2.0 | à faire |
| `apl` | Accessibilité potentielle localisée aux médecins généralistes | DREES | XLSX | commune | Licence Ouverte 2.0 | à faire |

## Détail

### Communes (`communes/communes.json`)

- Fichier : `data/communes.json` du paquet `@etalab/decoupage-administratif`
  version 6.0.0 (géographie au 1er janvier 2026).
- Téléchargement direct :
  https://cdn.jsdelivr.net/npm/@etalab/decoupage-administratif@6.0.0/data/communes.json
- Page du paquet : https://www.npmjs.com/package/@etalab/decoupage-administratif
- Contenu : un tableau JSON, un objet par commune, commune déléguée, commune
  associée ou arrondissement municipal, avec `code`, `nom`, `type`, `zone`,
  `departement`, `region`, `population`, `codesPostaux`.
- Point d'attention : la population de Mayotte date de 2017.

### Équipements (`bpe/BPE25.parquet` et `bpe/TYPEQU_2025.csv`)

- Page INSEE : https://www.insee.fr/fr/statistiques/8217525 (fichier détail
  des équipements géolocalisés, BPE 2025, publié en juillet 2026).
- Équipements, version Parquet (environ 160 Mo, non zippé) :
  https://www.insee.fr/fr/statistiques/fichier/8217525/BPE25.parquet
- Nomenclature des types d'équipements :
  https://www.insee.fr/fr/metadonnees/source/fichier/TYPEQU_2025.csv
- Dictionnaire des variables :
  https://www.insee.fr/fr/metadonnees/source/fichier/BPE25_anonymisee_dictionnaire_variables.html
- Un équipement par ligne, avec le code de sa commune (`DEPCOM`), son domaine
  (`DOM`, de A à G), son sous-domaine (`SDOM`) et son type (`TYPEQU`, par
  exemple C107 pour une école maternelle). Le comptage par commune ne demande
  aucun calcul géographique.
- Points d'attention :
  - **géographie 2025** : les codes communes sont ceux du 1er janvier 2025, à
    convertir vers 2026 en silver ;
  - **Paris, Lyon, Marseille** : la BPE utilise les codes d'arrondissement
    (75101 à 75120, 69381 à 69389, 13201 à 13216), jamais 75056, 69123 ou
    13055. Le silver rattache chaque arrondissement à sa commune grâce à la
    colonne `commune` des arrondissements dans `bronze.communes` ;
  - **données personnelles** : le fichier contient noms, raisons sociales et
    adresses. Le silver ne garde que les colonnes utiles aux indicateurs.
- Ancienne page data.gouv.fr du jeu de données :
  https://www.data.gouv.fr/datasets/base-permanente-des-equipements-2

### Prix immobiliers (`dvf/`)

- Page : https://www.data.gouv.fr/datasets/demandes-de-valeurs-foncieres
- Plusieurs millions de transactions par an : c'est la source qui justifie le
  partitionnement (par année) et le traitement distribué.
- Point d'attention : vérifier sur la page la période couverte et le millésime
  géographique des codes communes.

### Délinquance (`delinquance/`)

- Page : https://www.data.gouv.fr/datasets/bases-statistiques-communale-departementale-et-regionale-de-la-delinquance-enregistree-par-la-police-et-la-gendarmerie-nationales
- Prendre la base communale. Point d'attention : pour les petites communes,
  certaines valeurs sont masquées (secret statistique) ; il faudra décider
  comment les traiter en silver.

### Médecins généralistes (`apl/`)

- Page : https://www.data.gouv.fr/datasets/laccessibilite-potentielle-localisee-apl
- Fichier Excel avec plusieurs onglets : prendre l'APL aux médecins
  généralistes. Les dernières données publiées portent sur 2023.

## Millésimes et codes communes

Chaque année, des communes fusionnent et changent de code. Une source publiée
dans une géographie plus ancienne que 2026 peut contenir des codes qui
n'existent plus. Le test dbt `relationships` vers `stg_communes` les détecte ;
on les convertira avec la table de passage annuelle de l'INSEE.
