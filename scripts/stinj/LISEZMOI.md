# Données d'apparition — Pokémon Émeraude, version Stinj

Base de données pour un Pokédex externe. Tout est lu dans le code du jeu (dépôt `stinj-NoD/PkmnEmeraude`,
commit `97efddf4` du 21/12/2026) par `genere_donnees.py`. Les rencontres sauvages suivent le commit
`978dd950` du 24/12/2026 (Île de Pâques, Kranidos dans le Tunnel Désert), par `scripts/update_rencontres.py`, qui ajoute aussi les cadeaux et
rencontres uniques arrivés depuis (liste `SOURCES`). Rien n'est saisi à la main, sauf quelques
sources décrites plus bas (Pokémon de départ, Barpau, Pokémon errant, Kecleon).

## Fichiers

| Fichier | Contenu |
|---|---|
| `apparitions.csv` / `.json` | une ligne par Pokémon × lieu × méthode (1 920 lignes) |
| `especes.csv` / `.json` | une ligne par n° du Pokédex national (1 025) : nombre d'apparitions, régions, et sinon comment l'obtenir (évolution ou Œuf) |
| `genere_donnees.py` | le script qui refait tout depuis le dépôt du jeu |

## Colonnes de `apparitions`

| Colonne | Sens |
|---|---|
| `num` | n° du Pokédex national |
| `pokemon` | nom français affiché en jeu |
| `espece_id` | constante du jeu (`SPECIES_…`) ; distingue les formes (ex. `SPECIES_FLOETTE_RED`) |
| `region` | Hoenn, Groix, Svalbard ou Hawaï |
| `lieu` | nom du lieu tel que le jeu l'affiche (carte de la région, Pokédex) |
| `zone` | précision quand un même lieu a des tables différentes (étage, salle, case de l'île, partie du Parc Safari…). Vide = tout le lieu |
| `methode` | voir plus bas |
| `taux` | chance (en %) que **ce** Pokémon apparaisse quand une rencontre a lieu avec cette méthode, à cet endroit. Vide pour une rencontre unique, un cadeau, un échange |
| `niveau_min`, `niveau_max` | niveaux possibles |
| `condition` | ce qu'il faut avoir fait avant (accès à l'île, badge, Pokédex…) |
| `remarque` | précisions |
| `cartes` | identifiants des cartes du jeu (`MAP_…`), séparés par `|` |

## Méthodes

- **Herbes / Grotte / Bâtiment** : en marchant (hautes herbes dehors, n'importe où dans une grotte ou un bâtiment). 12 emplacements : 20, 20, 10, 10, 10, 10, 5, 5, 4, 4, 1, 1 %, sauf si la table a ses propres taux (`slot_rates`, la plupart des lieux de Hoenn).
- **Surf** et **Plongée (algues)** : 5 emplacements : 60, 30, 5, 4, 1 %, sauf taux propres à la table.
- **Éclate-Roc** : en cassant un rocher, 60, 30, 5, 4, 1 %.
- **Canne / Super Canne / Méga Canne** : chaque canne a sa propre table (70/30 ; 60/20/20 ; 40/40/15/4/1 %).
- **Rencontre unique**, **Cadeau**, **Œuf (cadeau)**, **Échange** : une seule fois dans la partie (sauf indication).
- **Apparition massive (télé)** : un jour, annoncée à la télé ; `taux` = chance pendant ce jour-là.
- **Pokémon errant** : Latias ou Latios, se déplace sur les routes après la Ligue.
- **Ultra-Brèche** : un Pokémon par visite, tiré parmi les espèces **pas encore attrapées**. `taux` = chance au départ (rien attrapé, de jour) ; il monte à mesure qu'on attrape les autres. Certaines familles changent la nuit (voir `remarque`).

## Particularités de cette version

- **Légendaires « après le 5e badge »** : 11 légendaires (Arceus, Boréas, Xerneas, Fulguris, Zygarde, Volcanion, Reshiram, Heatran, Entei, Sulfura, Démétéros) partagent l'emplacement d'un autre Pokémon. Avant le 5e badge, seul l'autre Pokémon sort ; après, c'est une fois sur deux. Les deux lignes sont dans le fichier : le `taux` du légendaire est déjà divisé par deux.
- **Îles d'après-Ligue** : Groix (après la Ligue), Svalbard (après Monsieur MILLIARDOR), Hawaï (après le Grand Manitou) ; la condition est rappelée sur chaque ligne.
- **Prof. Seko** : à 100 Pokémon attrapés, un Œuf au hasard parmi 24 Pokémon de départ ; à 400, un Œuf au hasard parmi 7 Pokémon rares.
- **Stinj** : Œuf d'Embrylex sur la Route 117 (dès le 3e badge), puis Celebi ou Évoli chromatique au choix après la Ligue.
- **Barpau** : 6 cases d'eau secrètes de la Route 119 (une fois sur deux, toutes cannes).
- Les cartes de Kanto présentes dans les fichiers du moteur (Rouge Feu / Vert Feuille), les cartes inutilisées et les Pokémon de la Zone de Combat (Pyramide, Tube) ne sont pas comptés : on ne peut pas y aller dans cette aventure.
- Pas de rencontres différentes selon l'heure dans les herbes (option désactivée) ; seule l'Ultra-Brèche dépend du jour et de la nuit.

## Bilan (`especes`)

- 708 espèces ont au moins une apparition ;
- 260 s'obtiennent seulement par évolution, 57 seulement par Œuf (Pension) ;
- toutes les espèces ont une apparition, une évolution ou un Œuf, et toutes les évolutions nécessaires peuvent se faire
  depuis le commit `978dd950` ; `build_stinj.py` liste celles qui ne le pourraient plus (Ogerpon, longtemps introuvable, est dans l'Ultra-Brèche depuis le 21/12/2026).

## Refaire les données

```
python3 genere_donnees.py /chemin/vers/PkmnEmeraude [dossier_de_sortie]
```

Il faut `arm-none-eabi-cpp` (fourni avec la chaîne de compilation GBA) : le script lit les fiches des
espèces après résolution des macros, pour avoir les vrais noms et numéros des formes.

Si seules les rencontres sauvages ont changé dans le jeu, cette commande suffit (sans chaîne de compilation) :

```
python3 scripts/update_rencontres.py /chemin/vers/PkmnEmeraude /chemin/vers/api-data
```

puis `build_stinj.py`, `build_rom_guide.py`, `build_rom_items.py`, `build_rom_map.py` et `build_index.py`.
