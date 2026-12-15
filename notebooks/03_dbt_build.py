# Databricks notebook source
# MAGIC %md
# MAGIC # 03 · Silver et gold : exécuter le projet dbt
# MAGIC
# MAGIC Lance `dbt build` sur le projet `dbt/qualite_vie` du dépôt, directement depuis
# MAGIC Databricks : dbt crée les tables silver et gold, charge les seeds (description des
# MAGIC indicateurs, poids du score) et exécute tous les tests, dans l'ordre des dépendances.
# MAGIC
# MAGIC | Couche | Table | Contenu |
# MAGIC |---|---|---|
# MAGIC | silver | `stg_communes` | les 34 875 communes actuelles de métropole et des DROM |
# MAGIC | silver | `passage_codes_communes` | ancien code ou arrondissement -> commune 2026 |
# MAGIC | silver | `stg_bpe` | un équipement par ligne, rattaché à sa commune 2026, sans données personnelles |
# MAGIC | gold | `indicateurs_commune` | une ligne par commune : indicateurs, score, rang dans le département |
# MAGIC | gold | `indicateurs_meta`, `poids_score` | seeds : libellés des indicateurs, poids du score |
# MAGIC
# MAGIC **Prérequis** : `00_setup`, `01_bronze_communes` et `02_bronze_bpe` exécutés.
# MAGIC
# MAGIC **Comment ça marche** : dbt n'exécute pas le SQL lui-même, il l'envoie à un
# MAGIC **SQL warehouse** Databricks. Ce notebook installe dbt, trouve le warehouse du
# MAGIC workspace, se connecte avec l'identité de la personne qui exécute le notebook
# MAGIC (aucun token à créer ni à écrire), puis lance `dbt build`.

# COMMAND ----------

# MAGIC %pip install "dbt-databricks>=1.11,<2" --quiet

# COMMAND ----------

dbutils.library.restartPython()

# COMMAND ----------

dbutils.widgets.text("catalog", "qualite_vie", "Catalogue")
dbutils.widgets.text("warehouse_id", "", "ID du SQL warehouse (vide : automatique)")
dbutils.widgets.dropdown("commande", "build", ["build", "run", "test", "seed"], "Commande dbt")

catalog = dbutils.widgets.get("catalog")
warehouse_id = dbutils.widgets.get("warehouse_id").strip()
commande = dbutils.widgets.get("commande")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Trouver le projet dbt et le copier hors du dépôt
# MAGIC
# MAGIC dbt écrit des fichiers de travail (`target/`, `logs/`) à côté du projet : on travaille
# MAGIC sur une copie dans `/tmp` pour ne pas les mélanger au dépôt Git.

# COMMAND ----------

import os
import shutil
from pathlib import Path


def dossier_du_notebook() -> Path:
    # Dans un notebook d'un Git folder, le dossier courant est celui du notebook
    if (Path.cwd() / "03_dbt_build.py").exists() or (Path.cwd().parent / "dbt").exists():
        return Path.cwd()
    chemin = dbutils.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get()
    return Path("/Workspace" + chemin).parent


projet_source = dossier_du_notebook().parent / "dbt" / "qualite_vie"
assert (projet_source / "dbt_project.yml").exists(), f"Projet dbt introuvable : {projet_source}"

projet = Path("/tmp/dbt_qualite_vie")
shutil.rmtree(projet, ignore_errors=True)
shutil.copytree(projet_source, projet, ignore=shutil.ignore_patterns("target", "logs", "profiles.yml"))
print(f"Projet copié depuis {projet_source}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Se connecter au SQL warehouse
# MAGIC
# MAGIC Le SDK Databricks (`databricks-sdk`, préinstallé) connaît déjà l'identité de la personne
# MAGIC qui exécute le notebook : on lui demande l'adresse du workspace, un jeton temporaire et la
# MAGIC liste des SQL warehouses. Le jeton reste en mémoire, dans une variable d'environnement :
# MAGIC il n'est écrit dans aucun fichier.

# COMMAND ----------

from databricks.sdk import WorkspaceClient

w = WorkspaceClient()
hote = w.config.host.replace("https://", "").rstrip("/")

entetes = w.config.authenticate()
jeton = entetes.get("Authorization", "").removeprefix("Bearer ").strip()
assert jeton, "Impossible d'obtenir un jeton de connexion depuis le notebook."

warehouses = list(w.warehouses.list())
assert warehouses, "Aucun SQL warehouse : en créer un (SQL Warehouses > Create), puis relancer."
if warehouse_id:
    warehouse = next(wh for wh in warehouses if wh.id == warehouse_id)
else:
    # De préférence un warehouse déjà démarré ; sinon le premier, qui démarrera à la première requête
    warehouse = sorted(warehouses, key=lambda wh: str(wh.state) != "State.RUNNING")[0]
http_path = f"/sql/1.0/warehouses/{warehouse.id}"
print(f"Workspace : {hote}")
print(f"SQL warehouse : {warehouse.name} ({warehouse.id}), état : {warehouse.state}")

# COMMAND ----------

profils = Path("/tmp/dbt_profils")
profils.mkdir(exist_ok=True)
(profils / "profiles.yml").write_text(f"""
qualite_vie:
  target: databricks
  outputs:
    databricks:
      type: databricks
      host: {hote}
      http_path: {http_path}
      token: "{{{{ env_var('DBT_DATABRICKS_TOKEN') }}}}"
      catalog: {catalog}
      schema: silver
      threads: 4
""")
os.environ["DBT_DATABRICKS_TOKEN"] = jeton

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Lancer dbt
# MAGIC
# MAGIC `dbt build` = `seed` + `run` + `test`, modèle par modèle dans l'ordre des dépendances.
# MAGIC Si un test échoue, les modèles qui dépendent de la table testée ne sont pas construits.
# MAGIC Le premier lancement peut prendre une à deux minutes, le temps que le warehouse démarre.

# COMMAND ----------

import json

import pandas as pd
from dbt.cli.main import dbtRunner

resultat = dbtRunner().invoke([
    commande,
    "--project-dir", str(projet),
    "--profiles-dir", str(profils),
    "--vars", json.dumps({"catalog": catalog}),
])

lignes = []
for r in (resultat.result or []):
    noeud = getattr(r, "node", None)
    lignes.append({
        "type": getattr(noeud, "resource_type", ""),
        "nom": getattr(noeud, "name", ""),
        "statut": str(r.status),
        "lignes_en_erreur": getattr(r, "failures", None),
        "duree_s": round(r.execution_time or 0, 1),
        "message": (r.message or "")[:200],
    })
if lignes:
    display(pd.DataFrame(lignes).astype(str))

if resultat.exception:
    raise resultat.exception
assert resultat.success, "dbt a signalé des erreurs : voir les lignes en statut error ou fail ci-dessus."
print("dbt build terminé sans erreur.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Aperçu du gold

# COMMAND ----------

gold = spark.table(f"{catalog}.gold.indicateurs_commune")
print(f"{gold.count()} communes dans gold.indicateurs_commune")
display(
    gold.where("code_insee IN ('75056', '69123', '13055', '63113', '01001')")
    .select("code_insee", "nom", "population", "score_services", "rang_departement",
            "services_essentiels", "nb_types_equipements", "medecins_generalistes_pour_10000_hab")
)
display(spark.sql(f"""
    SELECT services_essentiels, COUNT(*) AS communes, ROUND(AVG(score_services), 1) AS score_moyen
    FROM {catalog}.gold.indicateurs_commune
    GROUP BY services_essentiels
    ORDER BY services_essentiels
"""))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Étape suivante
# MAGIC
# MAGIC Exécuter `99_export_carte` : il exporte `gold.indicateurs_commune` (avec les libellés de
# MAGIC `gold.indicateurs_meta`) vers le fichier JSON de la carte.
