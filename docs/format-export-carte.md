# Format du fichier lu par la carte

Le notebook `99_export_carte` écrit ce fichier dans
`/Volumes/qualite_vie/gold/exports/indicateurs-communes.json`. La carte
(`python lancer.py`) lit le fichier JSON le plus récent déposé dans son
dossier `export/`.

```json
{
  "meta": {
    "titre": "Qualité de vie des communes",
    "description": "Texte court affiché sous le titre (facultatif)",
    "genere_le": "2027-01-15",
    "sources": ["INSEE, BPE 2025", "DGFiP, DVF"]
  },
  "indicateurs": [
    {
      "id": "medecins_pour_10000_hab",
      "label": "Médecins généralistes",
      "unite": "pour 10 000 hab.",
      "decimales": 1,
      "source": "INSEE, BPE 2025",
      "sens": 1,
      "description": "Nombre de médecins généralistes rapporté à la population."
    }
  ],
  "communes": [
    {"code_insee": "63113", "nom": "Clermont-Ferrand", "code_departement": "63", "medecins_pour_10000_hab": 12.4},
    {"code_insee": "01001", "nom": "L'Abergement-Clémenciat", "code_departement": "01", "medecins_pour_10000_hab": null}
  ]
}
```

## Règles

- **`communes`** (obligatoire) : une entrée par commune. Seul `code_insee` est
  indispensable : c'est la clé de jointure avec les contours.
  - Code INSEE **de la géographie au 1er janvier 2026**, en texte sur 5
    caractères (`"01001"`, `"2A004"`).
  - Paris, Lyon et Marseille : un seul code par ville (`75056`, `69123`,
    `13055`), pas les arrondissements.
  - Valeur manquante : `null`. La commune apparaît alors en gris.
- **`indicateurs`** (conseillé) : la description de chaque colonne à afficher,
  dans l'ordre de la liste déroulante. Le premier est affiché à l'ouverture.
  - `sens` : `1` si une valeur élevée est meilleure (médecins), `-1` si c'est
    l'inverse (délinquance), `0` si neutre (population).
  - Sans cette liste, la carte affiche toutes les colonnes numériques, avec
    leur nom pour libellé.
- **`meta`** (facultatif) : titre, date et sources, affichés dans le panneau.

## Contrôles faits par la carte au lancement

Le script affiche un rapport dans sa fenêtre :

- nombre de communes reconnues sur les 34 875 ;
- codes inconnus en géographie 2026 (commune fusionnée, autre millésime,
  arrondissement de Paris, Lyon ou Marseille) ;
- codes en double et valeurs non numériques.

Il tolère aussi un fichier qui ne contient qu'une liste de communes, ou du
JSON Lines (un objet par ligne, le format natif de Spark), et rattrape les
codes devenus des nombres (`1001` au lieu de `01001`).
