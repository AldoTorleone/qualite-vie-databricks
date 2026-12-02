# Databricks notebook source
# MAGIC %md
# MAGIC # 00 · Mise en place du catalogue
# MAGIC
# MAGIC Crée tout ce dont le projet a besoin dans Unity Catalog. À exécuter **une seule fois**
# MAGIC (le relancer ne casse rien : chaque commande utilise `IF NOT EXISTS`).
# MAGIC
# MAGIC | Objet | Nom | Rôle |
# MAGIC |---|---|---|
# MAGIC | Catalogue | `qualite_vie` | contient tout le projet |
# MAGIC | Schéma | `bronze` | données brutes, telles qu'elles arrivent |
# MAGIC | Schéma | `silver` | données nettoyées, une table par source (dbt) |
# MAGIC | Schéma | `gold` | une ligne par commune : indicateurs et score (dbt) |
# MAGIC | Volume | `bronze.fichiers_bruts` | fichiers téléchargés (CSV, JSON, XLSX…) |
# MAGIC
# MAGIC Si la création du catalogue est refusée, mettre `workspace` (le catalogue créé avec
# MAGIC le workspace) dans le widget `catalog` et relancer : seuls les schémas seront créés.

# COMMAND ----------

dbutils.widgets.text("catalog", "qualite_vie", "Catalogue")
catalog = dbutils.widgets.get("catalog")

# Un sous-dossier du Volume par source : on y dépose les fichiers téléchargés
SOURCES = ["communes", "bpe", "dvf", "delinquance", "apl"]

# COMMAND ----------

spark.sql(f"CREATE CATALOG IF NOT EXISTS `{catalog}` COMMENT 'Projet qualité de vie des communes'")

for schema, commentaire in [
    ("bronze", "Données brutes, sans filtrage, avec leur origine"),
    ("silver", "Données nettoyées, une table par source, clé = code INSEE 2026"),
    ("gold", "Une ligne par commune : indicateurs et score"),
]:
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS `{catalog}`.{schema} COMMENT '{commentaire}'")

spark.sql(
    f"CREATE VOLUME IF NOT EXISTS `{catalog}`.bronze.fichiers_bruts "
    "COMMENT 'Fichiers bruts téléchargés depuis les sources publiques'"
)

# COMMAND ----------

volume = f"/Volumes/{catalog}/bronze/fichiers_bruts"
for source in SOURCES:
    dbutils.fs.mkdirs(f"{volume}/{source}")

display(dbutils.fs.ls(volume))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Étape suivante
# MAGIC
# MAGIC Déposer les fichiers listés dans `docs/sources.md` dans le dossier de leur source
# MAGIC (Catalog > qualite_vie > bronze > fichiers_bruts > dossier > **Upload to this volume**),
# MAGIC puis exécuter `01_bronze_communes`.
