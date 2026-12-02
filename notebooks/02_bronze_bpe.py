# Databricks notebook source
# MAGIC %md
# MAGIC # 02 · Bronze : Base permanente des équipements (BPE 2025)
# MAGIC
# MAGIC **Source** : INSEE, fichier détail des équipements géolocalisés, BPE 2025 (publié en
# MAGIC juillet 2026). Une ligne par équipement : école, médecin, boulangerie, gare, piscine…
# MAGIC Près de 3 millions de lignes (2,85 millions dans la BPE 2024). Voir `docs/sources.md`.
# MAGIC
# MAGIC **Format** : on prend la version **Parquet** plutôt que le CSV zippé. Le Parquet
# MAGIC porte son schéma (noms et types des colonnes) : pas de séparateur ni d'encodage à
# MAGIC deviner, et Spark ne lit que les colonnes demandées.
# MAGIC
# MAGIC **Trois points d'attention pour le silver**, qu'on ne corrige pas ici :
# MAGIC 1. **Géographie 2025** : les codes communes (`DEPCOM`) sont ceux du 1er janvier 2025,
# MAGIC    alors que notre référentiel est en 2026. Les communes fusionnées au 1er janvier 2026
# MAGIC    devront être converties.
# MAGIC 2. **Paris, Lyon, Marseille** : la BPE localise les équipements par arrondissement
# MAGIC    (75101 à 75120, 69381 à 69389, 13201 à 13216) et n'utilise jamais 75056, 69123 ou 13055.
# MAGIC    Le silver rattachera chaque arrondissement à sa commune.
# MAGIC 3. **Données personnelles** : le fichier contient noms, raisons sociales et adresses.
# MAGIC    Le bronze garde la source intacte ; le silver ne conservera que ce qui sert aux
# MAGIC    indicateurs (minimisation des données, principe du RGPD).
# MAGIC
# MAGIC On charge aussi la **nomenclature des types d'équipements** (libellés des codes
# MAGIC `TYPEQU`), dans une seconde table.

# COMMAND ----------

# MAGIC %run ./outils_ingestion

# COMMAND ----------

dbutils.widgets.text("catalog", "qualite_vie", "Catalogue")
catalog = dbutils.widgets.get("catalog")

MILLESIME_GEO = 2025  # géographie des codes communes dans la BPE 2025
dossier = f"/Volumes/{catalog}/bronze/fichiers_bruts/bpe"

SOURCES = {
    "equipements": (
        "https://www.insee.fr/fr/statistiques/fichier/8217525/BPE25.parquet",
        f"{dossier}/BPE25.parquet",
    ),
    "types": (
        "https://www.insee.fr/fr/metadonnees/source/fichier/TYPEQU_2025.csv",
        f"{dossier}/TYPEQU_2025.csv",
    ),
}

table_equipements = f"`{catalog}`.bronze.bpe"
table_types = f"`{catalog}`.bronze.bpe_types"

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Récupérer les fichiers
# MAGIC
# MAGIC Si le téléchargement est bloqué, le message indique quel fichier déposer dans le
# MAGIC dossier `bpe` du Volume. Le fichier des équipements pèse environ 160 Mo.

# COMMAND ----------

fichier_equipements = recuperer_fichier(*SOURCES["equipements"])
fichier_types = recuperer_fichier(*SOURCES["types"])

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Lire les équipements
# MAGIC
# MAGIC Avec le Parquet, aucune option n'est nécessaire. On regarde aussi en combien de
# MAGIC **partitions** Spark découpe le fichier : chacune est lue par une tâche différente,
# MAGIC en parallèle (chapitre 2 du cours).

# COMMAND ----------

brut = spark.read.parquet(fichier_equipements)
bpe = ajouter_colonnes_techniques(brut, MILLESIME_GEO)

nb_partitions = brut.select(F.spark_partition_id().alias("p")).distinct().count()
print(f"{len(brut.columns)} colonnes, lues en {nb_partitions} partition(s)")
bpe.printSchema()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Contrôles avant écriture

# COMMAND ----------

colonnes_attendues = {"DEPCOM", "DOM", "SDOM", "TYPEQU", "LAMBERT_X", "LAMBERT_Y", "QUALITE_XY"}
manquantes = colonnes_attendues - set(brut.columns)
assert not manquantes, f"Colonnes absentes du fichier : {manquantes}. Le format de la BPE a-t-il changé ?"

controles = brut.agg(
    F.count("*").alias("equipements"),
    F.countDistinct("DEPCOM").alias("communes_distinctes"),
    F.sum(F.col("DEPCOM").isNull().cast("int")).alias("sans_commune"),
    F.sum(F.col("DEPCOM").isin("75056", "69123", "13055").cast("int")).alias("codes_plm_globaux"),
    F.sum(F.col("DEPCOM").rlike("^(751(0[1-9]|1[0-9]|20)|6938[1-9]|132(0[1-9]|1[0-6]))$").cast("int")).alias("arrondissements_plm"),
)
display(controles)

# COMMAND ----------

# MAGIC %md
# MAGIC Répartition par domaine (A : services aux particuliers, B : commerces, C : enseignement,
# MAGIC D : santé et action sociale, E : transports, F : sports, loisirs et culture, G : tourisme)
# MAGIC et qualité de la géolocalisation (B bonne, A acceptable, M mauvaise, _U indéterminée,
# MAGIC _Z sans objet).

# COMMAND ----------

display(brut.groupBy("DOM").count().orderBy("DOM"))
display(brut.groupBy("QUALITE_XY").count().orderBy(F.desc("count")))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Écrire la table bronze des équipements
# MAGIC
# MAGIC **Pas de partitionnement ici** : environ 160 Mo, c'est une petite table pour Spark.
# MAGIC Partitionner par département créerait une centaine de petits fichiers sans rien
# MAGIC accélérer (le problème des « small files »). On partitionnera DVF, beaucoup plus
# MAGIC volumineux, par année.

# COMMAND ----------

ecrire_bronze(
    bpe,
    table_equipements,
    f"BPE 2025 (INSEE), fichier détail des équipements géolocalisés, non filtré. Codes communes en géographie {MILLESIME_GEO}, arrondissements pour Paris, Lyon et Marseille.",
)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. Nomenclature des types d'équipements
# MAGIC
# MAGIC Petit CSV de l'INSEE : on détecte son encodage et son séparateur avant de le lire,
# MAGIC et on garde toutes les colonnes en texte (le bronze ne type rien).

# COMMAND ----------

encodage, separateur = detecter_format_csv(fichier_types)
print(f"Encodage : {encodage}, séparateur : {separateur!r}")

types_brut = (
    spark.read
    .option("header", True)
    .option("sep", separateur)
    .option("encoding", encodage)
    .option("inferSchema", False)
    .csv(fichier_types)
)
types = ajouter_colonnes_techniques(types_brut, MILLESIME_GEO)
display(types.limit(10))

# COMMAND ----------

ecrire_bronze(types, table_types, "Nomenclature des types d’équipements de la BPE 2025 (INSEE), telle que publiée.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 6. Vérification

# COMMAND ----------

display(spark.sql(f"""
    SELECT DEPCOM, TYPEQU, COUNT(*) AS nb
    FROM {table_equipements}
    WHERE DEPCOM = '63113'
    GROUP BY DEPCOM, TYPEQU
    ORDER BY nb DESC
    LIMIT 15
"""))
