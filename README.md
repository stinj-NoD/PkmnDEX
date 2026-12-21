# PkmnDEX

Pokédex web en français, hébergé sur GitHub Pages. Toutes les générations (1 025 espèces).

Pour chaque Pokémon, et **selon le jeu choisi** en haut de la page :

- l'arbre d'évolution avec le niveau ou la condition d'évolution valable dans ce jeu ;
- les lieux de capture (méthode, niveaux, probabilité) avec une carte schématique de la région ;
- les attaques apprises par niveau (type, catégorie, puissance, précision, PP).

## Fonctionnement

Le site est 100 % statique (HTML, CSS, JavaScript sans dépendance). Les données sont
pré-calculées dans `data/` à partir de [PokeAPI](https://pokeapi.co/) : le site ne dépend
donc pas de la disponibilité de l'API. Les images viennent du dépôt
[PokeAPI/sprites](https://github.com/PokeAPI/sprites).

## Mettre à jour les données

```sh
git clone --depth 1 https://github.com/PokeAPI/api-data.git /tmp/api-data
python3 scripts/build_data.py /tmp/api-data
```

## Tester en local

```sh
python3 -m http.server 8000
# puis ouvrir http://localhost:8000
```

## Publication

Dans les réglages du dépôt, **Settings → Pages**, choisir « Deploy from a branch », branche
`main`, dossier `/ (root)`.

## Limites connues

- PokeAPI ne fournit pas de coordonnées de lieux : la carte est schématique (villes, routes
  et autres lieux de la région, ceux où le Pokémon apparaît sont en vert).
- Les lieux de capture s'arrêtent à Épée/Bouclier ; Écarlate/Violet, Légendes Arceus et
  Légendes Z-A n'ont pas encore ces données dans PokeAPI.
- Seule la forme par défaut de chaque espèce est affichée (pas les formes régionales ni Méga).
