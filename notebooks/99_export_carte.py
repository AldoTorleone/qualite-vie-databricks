# Databricks notebook source
# MAGIC %md
# MAGIC # 99 · Export pour la carte interactive
# MAGIC
# MAGIC Écrit la table gold (une ligne par commune) dans un fichier JSON que la carte lit
# MAGIC directement. Le format est décrit dans `docs/format-export-carte.md`.
# MAGIC
# MAGIC **Ensuite** : télécharger le fichier depuis le Volume (Catalog > qualite_vie > gold >
# MAGIC exports > le fichier > Download), le déposer dans le dossier `export` de la carte et
# MAGIC lancer `python lancer.py`.
# MAGIC
# MAGIC **Avant que la table gold existe**, le notebook produit un export de test à partir
# MAGIC de `bronze.communes` (population seulement), pour vérifier toute la chaîne
# MAGIC Databricks → fichier → carte.

# COMMAND ----------

dbutils.widgets.text("catalog", "qualite_vie", "Catalogue")
dbutils.widgets.text("table", "gold.indicateurs_commune", "Table à exporter (schéma.table)")
dbutils.widgets.text("table_meta", "gold.indicateurs_meta", "Description des indicateurs (schéma.table)")
dbutils.widgets.text("titre", "Indicateurs par commune", "Sous-titre affiché sur la carte")

catalog = dbutils.widgets.get("catalog")
table = f"{catalog}.{dbutils.widgets.get('table')}"
table_meta = f"{catalog}.{dbutils.widgets.get('table_meta')}"
titre = dbutils.widgets.get("titre")

dossier_export = f"/Volumes/{catalog}/gold/exports"
fichier_export = f"{dossier_export}/indicateurs-communes.json"

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Lire la table à exporter

# COMMAND ----------

import json
from datetime import date

from pyspark.sql import functions as F
from pyspark.sql import types as T

TYPES_NUMERIQUES = (T.ByteType, T.ShortType, T.IntegerType, T.LongType, T.FloatType, T.DoubleType, T.DecimalType)
COLONNES_DESCRIPTIVES = ["code_insee", "nom", "code_departement"]

if spark.catalog.tableExists(table):
    df = spark.table(table)
    mode_test = False
    print(f"Export de {table}")
else:
    mode_test = True
    print(f"{table} n'existe pas encore : export de test depuis bronze.communes (population seulement).")
    df = (
        spark.table(f"{catalog}.bronze.communes")
        .where("type = 'commune-actuelle' AND zone IN ('metro', 'drom')")
        .select(
            F.col("code").alias("code_insee"),
            "nom",
            F.col("departement").alias("code_departement"),
            F.col("population").cast("long").alias("population"),
        )
    )

assert "code_insee" in df.columns, "La table doit avoir une colonne code_insee (code commune 2026)."

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Décrire les indicateurs
# MAGIC
# MAGIC La carte affiche pour chaque indicateur un libellé, une unité, un nombre de décimales,
# MAGIC une source et un sens (1 : plus c'est haut, mieux c'est ; -1 : l'inverse ; 0 : neutre).
# MAGIC Ces descriptions viennent de la table `gold.indicateurs_meta` (seed dbt
# MAGIC `seeds/indicateurs_meta.csv`, colonnes `ordre, id, label, unite, decimales, source, sens,
# MAGIC description`). Seules les colonnes décrites sont exportées, dans l'ordre de `ordre` ; les
# MAGIC compteurs bruts du gold (`nb_equipements`…) restent dans Databricks. Sans cette table,
# MAGIC toutes les colonnes numériques sont exportées, avec leur nom pour libellé.

# COMMAND ----------

colonnes_numeriques = [
    f.name for f in df.schema.fields
    if isinstance(f.dataType, TYPES_NUMERIQUES) and not f.name.startswith("_")
]

if mode_test:
    indicateurs = [{"id": "population", "label": "Population", "unite": "hab.", "decimales": 0,
                    "source": "INSEE, populations légales (via Etalab)", "sens": 0, "description": ""}]
elif spark.catalog.tableExists(table_meta):
    meta_df = spark.table(table_meta)
    if "ordre" in meta_df.columns:  # ordre de la liste déroulante de la carte
        meta_df = meta_df.orderBy("ordre")
    lignes_meta = meta_df.collect()
    indicateurs = [
        {
            "id": r["id"],
            "label": r["label"] or r["id"],
            "unite": r["unite"] or "",
            "decimales": int(r["decimales"]) if r["decimales"] is not None else 2,
            "source": r["source"] or "",
            "sens": int(r["sens"] or 0),
            "description": (r["description"] if "description" in r.asDict() else "") or "",
        }
        for r in lignes_meta
        if r["id"] in df.columns
    ]
    oublies = sorted(set(colonnes_numeriques) - {i["id"] for i in indicateurs})
    if oublies:
        print(f"Colonnes numériques sans description, non exportées : {oublies}")
else:
    print(f"{table_meta} absente : toutes les colonnes numériques sont exportées.")
    indicateurs = [{"id": c, "label": c, "unite": "", "decimales": 2, "source": "", "sens": 0, "description": ""}
                   for c in colonnes_numeriques]

assert indicateurs, "Aucun indicateur à exporter."
display(spark.createDataFrame(indicateurs))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Contrôles
# MAGIC
# MAGIC Un code en double ou une valeur nulle de code_insee signale un problème dans le gold :
# MAGIC on s'arrête plutôt que d'exporter une carte fausse.

# COMMAND ----------

colonnes = [c for c in COLONNES_DESCRIPTIVES if c in df.columns] + [i["id"] for i in indicateurs]
# Les décimaux Spark (DecimalType) ne passent pas en JSON : on les convertit en double
export_df = df.select([
    F.col(c).cast("double") if isinstance(df.schema[c].dataType, T.DecimalType) else F.col(c)
    for c in colonnes
])

controles = export_df.agg(
    F.count("*").alias("lignes"),
    F.countDistinct("code_insee").alias("codes_distincts"),
    F.sum(F.col("code_insee").isNull().cast("int")).alias("codes_nuls"),
).first()
print(controles.asDict())
assert controles["codes_nuls"] == 0, "Des lignes n'ont pas de code_insee."
assert controles["lignes"] == controles["codes_distincts"], "Des codes communes sont en double."

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Écrire le fichier JSON dans le Volume
# MAGIC
# MAGIC Environ 35 000 lignes : on rassemble le résultat sur le driver (`toPandas`) pour écrire
# MAGIC **un seul fichier** JSON lisible. Spark, lui, écrirait un dossier de fichiers
# MAGIC `part-…` (un par partition).

# COMMAND ----------

pdf = export_df.toPandas()
pdf = pdf.astype(object).where(pdf.notna(), None)  # NaN -> null en JSON

export = {
    "meta": {
        "titre": titre if not mode_test else "Export de test : population des communes",
        "description": "" if not mode_test else "Produit avant la table gold, depuis bronze.communes",
        "genere_le": date.today().isoformat(),
        "table": table if not mode_test else f"{catalog}.bronze.communes",
        "millesime_cog": 2026,
        "sources": sorted({i["source"] for i in indicateurs if i["source"]}),
    },
    "indicateurs": indicateurs,
    "communes": pdf.to_dict(orient="records"),
}

spark.sql(f"CREATE VOLUME IF NOT EXISTS `{catalog}`.gold.exports COMMENT 'Fichiers exportés pour la carte'")
with open(fichier_export, "w", encoding="utf-8") as f:
    # default : convertit les nombres numpy restants en nombres Python
    json.dump(export, f, ensure_ascii=False, default=lambda o: o.item() if hasattr(o, "item") else str(o))

import os
print(f"Fichier écrit : {fichier_export} ({os.path.getsize(fichier_export) / 1e6:.1f} Mo)")
print(f"{len(export['communes'])} communes, indicateurs : {[i['id'] for i in indicateurs]}")
