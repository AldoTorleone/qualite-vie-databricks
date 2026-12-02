# Databricks notebook source
# MAGIC %md
# MAGIC # Outils d'ingestion
# MAGIC
# MAGIC Fonctions partagées par les notebooks bronze. Ce notebook ne s'exécute pas seul :
# MAGIC les autres le chargent avec `%run ./outils_ingestion`.

# COMMAND ----------

import os
import shutil
import urllib.request

from pyspark.sql import DataFrame
from pyspark.sql import functions as F

USER_AGENT = "qualite-vie-databricks (projet etudiant Polytech Clermont)"


def recuperer_fichier(url: str, chemin: str) -> str:
    """Renvoie le chemin du fichier dans le Volume, en le téléchargeant s'il n'y est pas.

    Sur la Free Edition, certains sites sont bloqués : dans ce cas, le message
    d'erreur indique quel fichier déposer à la main, et où.
    """
    if os.path.exists(chemin):
        print(f"Fichier déjà présent : {chemin}")
    else:
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        print(f"Téléchargement de {url}")
        requete = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(requete, timeout=120) as reponse, open(chemin, "wb") as f:
                shutil.copyfileobj(reponse, f, length=1 << 20)
        except Exception as e:
            if os.path.exists(chemin):
                os.remove(chemin)  # pas de fichier à moitié écrit dans le Volume
            raise RuntimeError(
                f"Téléchargement impossible ({e}).\n"
                f"Télécharge le fichier depuis ton ordinateur : {url}\n"
                f"puis dépose-le dans {os.path.dirname(chemin)}/ "
                f"sous le nom {os.path.basename(chemin)}."
            ) from e
    print(f"Taille : {os.path.getsize(chemin) / 1e6:.1f} Mo")
    return chemin


def ajouter_colonnes_techniques(df: DataFrame, millesime_cog: int) -> DataFrame:
    """Ajoute la trace de l'origine de chaque ligne.

    _millesime_cog est la géographie dans laquelle la SOURCE code ses communes :
    elle peut être plus ancienne que celle du référentiel, et le silver s'en sert
    pour convertir les codes.
    """
    return df.select(
        "*",
        F.col("_metadata.file_path").alias("_source_file"),
        F.current_timestamp().alias("_ingested_at"),
        F.lit(millesime_cog).alias("_millesime_cog"),
    )


def detecter_format_csv(chemin: str) -> tuple:
    """Devine l'encodage et le séparateur d'un CSV.

    Les fichiers publics français mélangent UTF-8 et Latin-1, virgule et point-virgule.
    L'en-tête seul ne suffit pas pour l'encodage (il n'a souvent aucun accent) : on
    teste le premier Mo du fichier. Le séparateur est le caractère le plus fréquent
    de la ligne d'en-tête.
    """
    with open(chemin, "rb") as f:
        echantillon = f.read(1 << 20)
    try:
        echantillon.decode("utf-8")
        encodage = "UTF-8"
    except UnicodeDecodeError as e:
        # Une erreur dans les 3 derniers octets vient de la coupure de l'échantillon
        # au milieu d'un caractère : le fichier reste de l'UTF-8.
        encodage = "UTF-8" if e.start >= len(echantillon) - 3 else "ISO-8859-1"
    texte = echantillon.decode("utf-8" if encodage == "UTF-8" else "latin-1", errors="ignore")
    entete = texte.lstrip("﻿").splitlines()[0]
    separateur = max([";", ",", "\t", "|"], key=entete.count)
    return encodage, separateur


def ecrire_bronze(df: DataFrame, table: str, commentaire: str) -> None:
    """Remplace la table bronze par le contenu du DataFrame (Delta garde l'historique)."""
    (
        df.write
        .mode("overwrite")
        .option("overwriteSchema", "true")
        .saveAsTable(table)
    )
    commentaire = commentaire.replace("'", "’")
    spark.sql(f"COMMENT ON TABLE {table} IS '{commentaire}'")
    print(f"Table écrite : {table}")
