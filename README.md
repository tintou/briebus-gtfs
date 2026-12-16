# Briebus GTFS

GTFS du réseau de bus Briebus (Brie-Comte-Robert), généré à partir de :

- **OpenStreetMap** (via [Prism](https://github.com/Jungle-Bus/prism)) : arrêts (noms, positions, identifiants), séquences d'arrêts, tracés, noms et couleurs des lignes ;
- **`timetable/`** : horaires saisis à la main depuis `Horaires-Brie-Bus-2025.pdf`, car OSM/Prism ne peut pas les exprimer.

## Contenu

| Fichier | Rôle |
|---|---|
| `fetch_osm.py` | Télécharge un extrait OSM, filtre les relations de `osm_relations.txt`, lance Prism et écrit `osm/` |
| `osm_relations.txt` | Relations OSM (`route_master` et `route`) des lignes A, B, C, 1, 2, 3, 4 |
| `timetable/<ligne>.csv` | Horaires d'une ligne : une ligne par arrêt (dans l'ordre de la relation OSM), une colonne par trip, case vide = arrêt non desservi |
| `prism_config.json` | Informations de `feed_info.txt` (format de config Prism) |
| `build_gtfs.py` | Assemble OSM + horaires et écrit `gtfs/` (agence, calendriers et station « Poste » y sont définis) |
| `.github/workflows/gtfs.yml` | Publication mensuelle du zip |

Les identifiants suivent Prism : `n<id>` pour les arrêts, `r<id>` pour les routes (`route_master`), `r<id>#<n>` pour les trips et `r<id>` pour les tracés.

## Générer le GTFS

Prérequis : Python 3.12+, [`osmium-tool`](https://osmcode.org/osmium-tool/) et Prism.

```sh
pip install git+https://github.com/Jungle-Bus/prism
python fetch_osm.py          # ou : python fetch_osm.py extrait.osm.pbf
python build_gtfs.py         # écrit gtfs/
(cd gtfs && zip ../briebus_gtfs.zip *.txt)
```

`fetch_osm.py` télécharge l'extrait Seine-et-Marne de [download.openstreetmap.fr](https://download.openstreetmap.fr/extracts/europe/france/ile_de_france/) , le met à jour avec les diffs de réplication minute par minute (`pyosmium-up-to-date`) ; `osm/` est ignoré par git.

## Publication automatique

Le workflow GitHub s'exécute le 1er de chaque mois (et à la demande) : il régénère le feed à partir de données OSM fraîches et publie `briebus_gtfs.zip` sur GitHub Pages (`https://<utilisateur>.github.io/<dépôt>/briebus_gtfs.zip`, URL stable). Il faut activer Pages dans les réglages du dépôt avec la source « GitHub Actions ».

## Mettre à jour

- **Arrêts, tracés, noms, couleurs** : corriger OSM ; la prochaine génération les reprend.
- **Horaires** : modifier `timetable/*.csv`. La liste des `stop_id` doit correspondre exactement à la route OSM, sinon `build_gtfs.py` s'arrête avec une erreur.
- **Jours de circulation** : `LINE_SERVICE` dans `build_gtfs.py` (A, B, C le mercredi ; 1 à 4 les mardi, vendredi et dimanche ; jours fériés exclus).
- **Nouvelles relations OSM** : mettre à jour `osm_relations.txt`, `timetable/` et `LINE_SERVICE`.

## Licences

- **Code** (`build_gtfs.py`, `fetch_osm.py`, workflow) : [GNU GPLv3](LICENSE).
- **Flux GTFS** : [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/), comme les données OpenStreetMap dont il dérive. Attribution requise : © contributeurs [OpenStreetMap](https://www.openstreetmap.org/copyright).
