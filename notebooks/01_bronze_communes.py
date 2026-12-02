# Databricks notebook source
# MAGIC %md
# MAGIC # 01 · Bronze : référentiel des communes 2026
# MAGIC
# MAGIC **Source** : liste officielle des communes au 1er janvier 2026 publiée par Etalab
# MAGIC (paquet `@etalab/decoupage-administratif` 6.0.0, d'après le Code officiel géographique
# MAGIC de l'INSEE), avec la population légale et les codes postaux. Voir `docs/sources.md`.
# MAGIC
# MAGIC **Ce que fait ce notebook** : il lit le fichier JSON brut déposé dans le Volume et
# MAGIC l'écrit tel quel dans la table Delta `bronze.communes`.
# MAGIC
# MAGIC **Règle du bronze** : on ne filtre rien et on ne renomme rien. Le fichier contient aussi
# MAGIC les communes déléguées, associées et les arrondissements de Paris, Lyon et Marseille :
# MAGIC on les garde ici, et c'est le modèle silver (dbt) qui ne retient que les communes
# MAGIC actuelles. Ainsi, si une règle de nettoyage change, on n'a pas besoin de réingérer.
# MAGIC
# MAGIC On ajoute seulement trois colonnes techniques, préfixées par `_` :
# MAGIC `_source_file` (fichier d'origine), `_ingested_at` (date du chargement) et
# MAGIC `_millesime_cog` (géographie de référence).

# COMMAND ----------

dbutils.widgets.text("catalog", "qualite_vie", "Catalogue")
dbutils.widgets.text("millesime", "2026", "Millésime du COG")

catalog = dbutils.widgets.get("catalog")
millesime = int(dbutils.widgets.get("millesime"))

dossier = f"/Volumes/{catalog}/bronze/fichiers_bruts/communes"
fichier = f"{dossier}/communes.json"
table = f"`{catalog}`.bronze.communes"

URL_SOURCE = "https://cdn.jsdelivr.net/npm/@etalab/decoupage-administratif@6.0.0/data/communes.json"

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Récupérer le fichier
# MAGIC
# MAGIC Si le fichier n'est pas encore dans le Volume, on tente de le télécharger. Sur la Free
# MAGIC Edition, l'accès Internet est limité : si le téléchargement est refusé, télécharger le
# MAGIC fichier à l'adresse ci-dessous depuis son ordinateur, puis le déposer dans le dossier
# MAGIC `communes` du Volume.

# COMMAND ----------

import os
import urllib.request

if os.path.exists(fichier):
    print(f"Fichier déjà présent : {fichier}")
else:
    try:
        urllib.request.urlretrieve(URL_SOURCE, fichier)
        print(f"Téléchargé : {fichier}")
    except Exception as e:
        raise RuntimeError(
            f"Téléchargement impossible ({e}).\n"
            f"Télécharge le fichier depuis ton ordinateur : {URL_SOURCE}\n"
            f"puis dépose-le dans {dossier}/ sous le nom communes.json."
        ) from e

print(f"Taille : {os.path.getsize(fichier) / 1e6:.1f} Mo")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Lire le JSON
# MAGIC
# MAGIC Le fichier est **un seul tableau JSON** d'environ 37 600 objets, réparti sur plusieurs lignes :
# MAGIC il faut l'option `multiLine`. Sans elle, Spark attend un objet par ligne (format JSON
# MAGIC Lines) et ne produit qu'une colonne `_corrupt_record`.
# MAGIC
# MAGIC Spark infère le schéma en parcourant le fichier. Les champs absents de certains objets
# MAGIC (par exemple `chefLieu`, présent seulement pour les communes déléguées) deviennent des
# MAGIC colonnes à `null` pour les autres lignes.

# COMMAND ----------

from pyspark.sql import functions as F

brut = (
    spark.read
    .option("multiLine", True)
    .json(fichier)
)

bronze = brut.select(
    "*",
    F.col("_metadata.file_path").alias("_source_file"),
    F.current_timestamp().alias("_ingested_at"),
    F.lit(millesime).alias("_millesime_cog"),
)

bronze.printSchema()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Contrôles avant écriture
# MAGIC
# MAGIC On vérifie que la lecture s'est bien passée : pas de lignes corrompues, et une
# MAGIC répartition par type cohérente (environ 34 900 communes actuelles en 2026).

# COMMAND ----------

assert "_corrupt_record" not in brut.columns, "Lecture JSON ratée : vérifier l'option multiLine"

nb_lignes = bronze.count()
print(f"{nb_lignes} lignes lues")

display(
    bronze.groupBy("type", "zone")
    .count()
    .orderBy("type", "zone")
)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Écrire la table bronze
# MAGIC
# MAGIC `overwrite` : à chaque exécution, la table est remplacée par le contenu du fichier.
# MAGIC Delta garde les versions précédentes : on peut revenir en arrière avec le time travel
# MAGIC (`DESCRIBE HISTORY`, puis `SELECT ... VERSION AS OF n`).

# COMMAND ----------

(
    bronze.write
    .mode("overwrite")
    .option("overwriteSchema", "true")
    .saveAsTable(table)
)

spark.sql(f"""
    COMMENT ON TABLE {table} IS
    'Référentiel brut des communes au 1er janvier {millesime} (Etalab decoupage-administratif 6.0.0). Non filtré.'
""")

display(spark.sql(f"DESCRIBE HISTORY {table}").select("version", "timestamp", "operation", "operationMetrics"))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. Aperçu

# COMMAND ----------

display(
    spark.table(table)
    .where(F.col("code").isin("63113", "75056", "75101", "97411"))
    .select("code", "nom", "type", "zone", "departement", "region", "population", "codesPostaux")
)
