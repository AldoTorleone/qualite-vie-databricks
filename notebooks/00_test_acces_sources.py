# Databricks notebook source
# MAGIC %md
# MAGIC # 00 · Tester l'accès aux sources depuis Databricks
# MAGIC
# MAGIC Sur la Free Edition, les notebooks n'ont accès qu'à une liste restreinte de domaines
# MAGIC Internet, et cette liste n'est pas publiée. Ce notebook teste chaque domaine dont le
# MAGIC projet a besoin, pour savoir quelles sources les notebooks bronze peuvent télécharger
# MAGIC eux-mêmes.
# MAGIC
# MAGIC - **joignable** : le notebook bronze téléchargera le fichier tout seul ;
# MAGIC - **bloqué** : il faut télécharger le fichier depuis son ordinateur et le déposer dans le Volume.
# MAGIC
# MAGIC Le notebook ne télécharge aucun fichier : il ouvre seulement chaque adresse, puis la referme.

# COMMAND ----------

import pandas as pd
import requests
from urllib.parse import urlparse

DELAI = 15  # secondes : un domaine bloqué peut ne jamais répondre


def tester(url: str) -> tuple:
    """Renvoie (verdict, détail).

    Une réponse HTTP prouve que le domaine est joignable, même une 404 (la racine
    d'un serveur de fichiers n'a souvent pas de page). Une 403 ou une 407 peut en
    revanche venir d'un proxy qui bloque : on la signale comme « à vérifier ».
    """
    try:
        reponse = requests.get(url, timeout=DELAI, stream=True, allow_redirects=True)
        reponse.close()
    except requests.exceptions.RequestException as e:
        return "bloqué", type(e).__name__
    if reponse.status_code in (403, 407):
        return "à vérifier", f"HTTP {reponse.status_code}"
    return "joignable", f"HTTP {reponse.status_code}"


# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Domaines utilisés par le projet

# COMMAND ----------

DOMAINES = {
    "Communes (cdn.jsdelivr.net)": "https://cdn.jsdelivr.net/npm/@etalab/decoupage-administratif@6.0.0/package.json",
    "API data.gouv.fr": "https://www.data.gouv.fr/api/1/site/",
    "Fichiers data.gouv.fr (static)": "https://static.data.gouv.fr/",
    "Fichiers data.gouv.fr (object storage)": "https://object.files.data.gouv.fr/",
    "INSEE": "https://www.insee.fr/",
    "DREES": "https://data.drees.solidarites-sante.gouv.fr/",
}

resultats_domaines = pd.DataFrame(
    [(nom, urlparse(url).netloc, *tester(url)) for nom, url in DOMAINES.items()],
    columns=["source", "domaine", "verdict", "détail"],
)
display(resultats_domaines)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Fichiers de chaque jeu de données data.gouv.fr
# MAGIC
# MAGIC Si l'API data.gouv.fr est joignable, on liste les fichiers de chaque jeu de données
# MAGIC (titre, format, taille, date) et on teste le domaine où chacun est réellement hébergé :
# MAGIC il peut différer de data.gouv.fr. Ce tableau sert aussi à choisir les fichiers à prendre.

# COMMAND ----------

JEUX = {
    "bpe": "base-permanente-des-equipements-2",
    "dvf": "demandes-de-valeurs-foncieres",
    "delinquance": "bases-statistiques-communale-departementale-et-regionale-de-la-delinquance-enregistree-par-la-police-et-la-gendarmerie-nationales",
    "apl": "laccessibilite-potentielle-localisee-apl",
}

api_ok = resultats_domaines.loc[resultats_domaines["source"] == "API data.gouv.fr", "verdict"].item() == "joignable"
lignes = []
verdict_par_domaine = {}

if not api_ok:
    print("API data.gouv.fr bloquée : impossible de lister les fichiers depuis Databricks.")
else:
    for dossier, slug in JEUX.items():
        try:
            jeu = requests.get(f"https://www.data.gouv.fr/api/1/datasets/{slug}/", timeout=DELAI).json()
        except (requests.exceptions.RequestException, ValueError) as e:
            lignes.append((dossier, f"Lecture de l'API impossible ({type(e).__name__})", None, None, None, None, None))
            continue
        for ressource in jeu.get("resources", []):
            if ressource.get("type") != "main":
                continue  # on ignore la documentation et les annexes
            domaine = urlparse(ressource["url"]).netloc
            if domaine not in verdict_par_domaine:
                verdict_par_domaine[domaine] = tester(ressource["url"])[0]
            taille = ressource.get("filesize")
            lignes.append((
                dossier,
                ressource.get("title"),
                (ressource.get("format") or "").lower(),
                round(taille / 1e6, 1) if taille else None,
                (ressource.get("last_modified") or "")[:10],
                domaine,
                verdict_par_domaine[domaine],
            ))

fichiers = pd.DataFrame(lignes, columns=["dossier", "fichier", "format", "taille_mo", "modifié_le", "domaine", "verdict"])
display(fichiers)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Bilan par source

# COMMAND ----------

def bilan(dossier: str) -> str:
    if dossier == "communes":
        return resultats_domaines.loc[resultats_domaines["source"].str.startswith("Communes"), "verdict"].item()
    if not api_ok:
        return "bloqué (API data.gouv.fr)"
    verdicts = set(fichiers.loc[fichiers["dossier"] == dossier, "verdict"].dropna())
    if not verdicts:
        return "aucun fichier trouvé"
    return "joignable" if verdicts == {"joignable"} else "bloqué ou partiel"


display(pd.DataFrame(
    [(d, bilan(d)) for d in ["communes", *JEUX]],
    columns=["dossier", "téléchargement automatique"],
))
