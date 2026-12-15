# Qualité de vie des communes françaises

Projet du cours « A journey into the world of Data using Databricks / Spark ».

Nous construisons sur Databricks la chaîne de données d'une carte de la qualité
de vie par commune : ingestion de sources publiques (INSEE, DVF, SSMSI, DREES),
nettoyage, calcul d'indicateurs, puis un score par commune. Ce dépôt contient
la partie data du projet (le MVP présenté en cours) ; la carte interactive
consomme la table finale.

## Architecture

Le projet suit l'architecture médaillon vue en cours. Toutes les tables vivent
dans le catalogue Unity Catalog `qualite_vie`.

```
Fichiers bruts                Bronze                 Silver                    Gold
(Volume Unity Catalog)        données telles         nettoyées, une table      une ligne par commune
                              qu'elles arrivent      par source, clé =         indicateurs et score
                                                     code INSEE 2026
communes.json  ──notebook──►  bronze.communes  ─dbt─► silver.stg_communes  ─dbt─► gold.indicateurs_commune
BPE, DVF, ...  ──notebook──►  bronze.<source>  ─dbt─► silver.stg_<source>  ─dbt─► gold.score_commune
```

- **Bronze** (notebooks PySpark, dossier `notebooks/`) : on lit les fichiers
  bruts du Volume et on les écrit en tables Delta sans rien filtrer, avec la
  trace de leur origine (`_source_file`, `_ingested_at`).
- **Silver et gold** (dbt, dossier `dbt/qualite_vie/`) : nettoyage, jointures sur
  le code INSEE, indicateurs et score, avec des tests et une documentation
  générés par dbt.

La clé de toutes les jointures est le code INSEE de la commune, dans la
géographie au 1er janvier 2026. Chaque source doit y être ramenée.

## Organisation du dépôt

```
notebooks/
  00_setup.py                 crée le catalogue, les schémas et le Volume (une seule fois)
  00_test_acces_sources.py    vérifie quelles sources Databricks peut télécharger lui-même
  outils_ingestion.py         fonctions partagées (téléchargement, colonnes techniques, écriture)
  01_bronze_communes.py       référentiel des communes 2026 -> bronze.communes
  02_bronze_bpe.py            équipements BPE 2025 -> bronze.bpe, bronze.bpe_types
  03_dbt_build.py             lance dbt build depuis Databricks (silver, gold, seeds, tests)
  99_export_carte.py          table gold -> fichier JSON lu par la carte interactive
dbt/qualite_vie/
  dbt_project.yml
  profiles.example.yml        modèle de connexion à adapter (ne pas committer le vrai)
  macros/                     noms de schémas silver / gold sans préfixe
  models/sources.yml          tables bronze utilisées par dbt
  models/silver/              communes, table de passage des codes, équipements BPE
  models/gold/                indicateurs_commune : une ligne par commune, score, rang
  seeds/                      description des indicateurs, poids du score (CSV versionnés)
  tests/                      tests métier écrits en SQL (+ tests/generic/)
docs/sources.md               où télécharger chaque fichier, licence, millésime
docs/format-export-carte.md   format du fichier JSON lu par la carte
```

## Démarrage

1. **Un seul workspace pour le binôme.** Sur la Free Edition, un catalogue n'est
   visible que dans le workspace où il a été créé. L'un de nous invite l'autre
   dans son workspace (Settings > Identity and access > Users) pour partager
   les mêmes tables et les mêmes fichiers.
2. **Relier le dépôt.** Dans Databricks : Workspace > Create > Git folder, avec
   l'URL de ce dépôt. Configurer d'abord un token GitHub dans
   Settings > Linked accounts.
3. **Créer le catalogue.** Ouvrir `notebooks/00_setup.py` et l'exécuter.
4. **Tester l'accès aux sources.** Exécuter `notebooks/00_test_acces_sources.py`.
   Il indique, pour chaque source, si Databricks peut télécharger le fichier
   lui-même (la Free Edition bloque une partie d'Internet).
5. **Déposer les fichiers bloqués.** Pour chaque source signalée comme bloquée,
   télécharger le fichier depuis son ordinateur (adresses dans
   `docs/sources.md`) et le déposer dans le Volume
   `/Volumes/qualite_vie/bronze/fichiers_bruts/<source>/` (Catalog > qualite_vie >
   bronze > fichiers_bruts > Upload to this volume).
6. **Charger le bronze.** Exécuter les notebooks numérotés dans l'ordre
   (`01_bronze_communes`, `02_bronze_bpe`…) : chacun télécharge ses fichiers
   s'il le peut, sinon il utilise ceux déposés dans le Volume.
7. **Construire le silver et le gold.** Exécuter `notebooks/03_dbt_build.py` :
   il installe dbt, se connecte au SQL warehouse du workspace avec l'identité de
   la personne connectée (aucun token à créer) et lance `dbt build`. Un tableau
   liste chaque modèle et chaque test avec son statut. dbt peut aussi être lancé
   depuis un ordinateur avec `profiles.example.yml`, ou par un job Databricks.
8. **Exporter pour la carte.** Exécuter `notebooks/99_export_carte.py`, puis
   télécharger `indicateurs-communes.json` depuis le Volume
   (Catalog > qualite_vie > gold > exports > Download) et le déposer dans le
   dossier `export/` de la carte. Tant que la table gold n'existe pas, le
   notebook produit un export de test (population).

## Règles de travail

- On ne travaille jamais directement sur `main` : une branche par
  fonctionnalité, puis une pull request relue par l'autre membre du binôme.
- Pas de données dans Git (fichiers bruts, exports). Elles vont dans le Volume.
- Pas de secrets dans Git : le vrai `profiles.yml` et les tokens restent en
  local ou dans les secrets Databricks.
- Chaque table et chaque colonne importante est documentée dans les fichiers
  `.yml` de dbt.

## Feuille de route du MVP

- [x] Structure du dépôt, catalogue, référentiel des communes en bronze
- [x] Modèle silver des communes et premiers tests
- [x] Bronze et silver : équipements (BPE), anciens codes et arrondissements convertis
- [ ] Bronze et silver : prix immobiliers (DVF), partitionné par année
- [ ] Bronze et silver : délinquance communale (SSMSI)
- [ ] Bronze et silver : accès aux médecins généralistes (APL, DREES)
- [x] Gold : indicateurs par commune, score pondéré, rang par département (BPE)
- [x] Export JSON pour la carte (notebook 99, mode test avant le gold)
- [ ] Tableau de bord Databricks
- [ ] Slides et répétition de la présentation (livrables le 19 janvier)
