# PkmnDEX

Pokédex web en français, hébergé sur GitHub Pages. Toutes les générations (1 025 espèces).

Pour chaque Pokémon, et **selon le jeu choisi** en haut de la page :

- l'arbre d'évolution avec le niveau ou la condition d'évolution valable dans ce jeu ;
- les lieux de capture (méthode, niveaux, probabilité) avec la carte de la région, où les lieux sont allumés ;
- les attaques apprises par niveau (type, catégorie, puissance, précision, PP).

## Fonctionnement

Le site est 100 % statique (HTML, CSS, JavaScript sans dépendance). Les données sont
pré-calculées dans `data/` à partir de [PokeAPI](https://pokeapi.co/) : le site ne dépend
donc pas de la disponibilité de l'API. Les images viennent du dépôt
[PokeAPI/sprites](https://github.com/PokeAPI/sprites).

Le site s'installe comme une application (mobile ou ordinateur) et fonctionne sans
internet : les fiches consultées sont gardées sur l'appareil, et le bouton « Tout
télécharger » en bas de la liste enregistre tout le Pokédex (environ 15 Mo).

## Cartes

Les cartes sont dessinées par le site à partir de coordonnées :

- Kanto, Hoenn, Johto et Sinnoh : positions issues des données de carte des jeux
  (projets [pret](https://github.com/pret) : pokefirered, pokeemerald, pokecrystal, pokeplatinum) ;
- Unys, Kalos, Alola et Galar : positions placées à la main dans `scripts/maps_manual.py` (approximatives).

`python3 scripts/build_maps.py` régénère `data/maps/`.

## Mettre à jour les données

```sh
git clone --depth 1 https://github.com/PokeAPI/api-data.git /tmp/api-data
python3 scripts/build_data.py /tmp/api-data
python3 scripts/build_maps.py
```

Après une mise à jour du site, changer le numéro de version de `SHELL_CACHE` dans `sw.js`.

## Tester en local

```sh
python3 -m http.server 8000
# puis ouvrir http://localhost:8000
```

## Publication

Dans les réglages du dépôt, **Settings → Pages**, choisir « Deploy from a branch », branche
`main`, dossier `/ (root)`.

## Limites connues

- Les cartes d'Unys, Kalos, Alola et Galar sont approximatives. Hisui et Paldea n'ont pas de
  carte, faute de données de capture dans PokeAPI.
- Les lieux de capture s'arrêtent à Épée/Bouclier ; Écarlate/Violet, Légendes Arceus et
  Légendes Z-A n'ont pas encore ces données dans PokeAPI.
- Seule la forme par défaut de chaque espèce est affichée (pas les formes régionales ni Méga).
