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
télécharger » en bas de la liste enregistre tout le Pokédex (environ 25 Mo).

## Cartes

Chaque fiche affiche la vraie carte de la région, tirée des jeux et hébergée par
[Poképédia](https://www.pokepedia.fr/), avec les lieux de capture marqués par-dessus.
Les images ne sont pas copiées dans le dépôt : le site les charge depuis Poképédia et le
service worker les garde en cache pour l'usage hors ligne.

Position des lieux sur chaque image (`data/maps/<région>.json`, en pixels de l'image) :

- Hoenn et Sinnoh : grille exacte des cartes du jeu (projets [pret](https://github.com/pret)
  pokeemerald et pokeplatinum) ;
- Kanto, Johto et Galar : grille des jeux (pokefirered, pokecrystal) ou positions à la main,
  recalées sur l'illustration par des points de repère (`CONTROL` dans `scripts/build_maps.py`) ;
- Unys, Kalos et Alola : repérées automatiquement sur les images « Localisation » de Poképédia
  (`scripts/map_positions/`) ;
- Îles Sevii : grille de Rouge Feu / Vert Feuille ; Isolarmure et Couronneige : curseur repéré sur
  les captures « Localisation » de Poképédia (`scripts/map_positions/locate_dlc_*.py`) ;
- Hisui, Paldea, Septentria et Rhode : positions relevées sur les cartes de chaque lieu publiées par
  [Bulbagarden Archives](https://archives.bulbagarden.net/), puis recalées sur l'image de Poképédia par des points de
  repère (`scripts/map_positions/`). Elles sont approximatives pour Hisui et Paldea, dont l'image est une illustration ;
- quelques lieux sont placés à la main (`EXTRA` dans `scripts/build_maps.py`).

`python3 scripts/build_maps.py` régénère `data/maps/`.

## Émeraude Stinj (ROM perso)

Le sélecteur de jeu propose aussi « Émeraude Stinj », la ROM perso tirée du dépôt privé
PkmnEmeraude (pokeemerald-expansion). Les 1 025 Pokémon y existent ; ceux qui n'ont aucun moyen
d'être obtenus (objet d'évolution que le jeu ne donne pas…) sont listés par `build_stinj.py`. Les données sont
lues dans le code de la ROM par `scripts/build_stinj.py` :

- lieux d'apparition : `scripts/stinj/apparitions.json` et `especes.json`, générés dans le dépôt
  du jeu (rencontres, cadeaux, Œufs, échanges, Ultra-Brèche, légendaires « après le 5e badge ») ;
  sans lieu, la fiche dit quel Pokémon faire évoluer ou laisser à la Pension ;
- attaques par niveau (`level_up_learnsets/gen_9.h`) et évolutions de la ROM ;
- CT/CS et tuteurs calculés comme le jeu (`make_teachables.py`, attaques quasi universelles comprises), attaques des formes
  régionales (`forms[].mv`) et attaques données par le code du jeu, comme Vitesse Extrême sur l'Œuf de Stinj (`special`) ;
- sans lieu, la fiche donne les étapes (Œuf, évolutions) et les lieux du Pokémon de départ (champ `get`) ;
- `scripts/stinj/numeros.json` garde le numéro de chaque lieu : il ne change jamais, car les appareils gardent des fiches ;
- cartes de l'Île de Groix, du Svalbard, d'Hawaï et de l'Île de Pâques : rendues à partir des vraies cartes du jeu,
  assemblées par leurs connexions (`assets/maps/`).
- lieux des îles nommés comme dans la ROM : Routes 135 à 155 avec le texte de leur panneau
  (`tools/ile/routes_iles.py`), secteurs de Groix en sous-zones.

## Mettre à jour les données

```sh
git clone --depth 1 https://github.com/PokeAPI/api-data.git /tmp/api-data
python3 scripts/build_data.py /tmp/api-data
python3 scripts/build_maps.py
python3 scripts/build_stinj.py /chemin/vers/PkmnEmeraude /tmp/api-data
python3 scripts/build_rom_map.py /chemin/vers/PkmnEmeraude /tmp/api-data
python3 scripts/build_rom_guide.py /chemin/vers/PkmnEmeraude /tmp/api-data
python3 scripts/build_items.py /tmp/api-data
python3 scripts/build_rom_items.py /chemin/vers/PkmnEmeraude /tmp/api-data
python3 scripts/build_index.py
python3 scripts/build_plans.py /chemin/vers/PkmnEmeraude
python3 scripts/build_soluces.py
```

Lieux des objets, des CS et des CT : `build_items.py` les lit sur Poképédia ; ceux qui y manquent sont écrits à la main dans
`scripts/objets_lieux.txt` (format en tête du fichier). La liste `#/objets` affiche le premier lieu, `#/objets/cs` ouvre les CS.

Après une mise à jour du site, augmenter `APP_VERSION` (et la date) dans `version.js` : le numéro s'affiche en haut de page et les appareils déjà passés sur le site téléchargent alors les nouveaux fichiers.

## Tester en local

```sh
python3 -m http.server 8000
# puis ouvrir http://localhost:8000
```

## Publication

Dans les réglages du dépôt, **Settings → Pages**, choisir « Deploy from a branch », branche
`main`, dossier `/ (root)`.

## Limites connues

- Pas de carte pour l'Institut Myrtille (Écarlate et Violet), ni pour l'Île Ténébra, absente de la carte de Rhode.
- Les lieux de capture s'arrêtent à Épée/Bouclier ; Écarlate/Violet, Légendes Arceus et
  Légendes Z-A n'ont pas encore ces données dans PokeAPI.
- Seule la forme par défaut de chaque espèce est affichée (pas les formes régionales ni Méga).

## Sur chaque fiche

Pour le jeu choisi : faiblesses et résistances (table des types de la génération, types d'origine
comme Mélofée Normal avant la 6G), talents (dont le talent caché à partir de la 5G), évolutions, lieux de
capture, capture et élevage (taux de capture, sexe, groupes d'Œufs, éclosion, chance chromatique) et
attaques (par niveau, CT/CS avec leur numéro, reproduction, tuteur). Les formes (régionales, Méga,
Gigamax, autres) ont chacune leur carte : types, statistiques, talents, faiblesses, et si elles existent dans le jeu. L'illustration a une version chromatique et le cri du Pokémon.

Pour Émeraude Stinj, `scripts/build_stinj.py` lit aussi dans la ROM les types, talents et données
d'élevage (`species_info`), la chance chromatique (`SHINY_ODDS_JOUEUR`, Charme Chroma), les CT/CS
(`tms_hms.h`), les tuteurs (scripts du jeu), les attaques apprenables (`all_learnables.json`) et Œuf (`egg_moves.h`), ainsi que les formes régionales obtenables (rencontres, scripts et leurs évolutions).
Les conditions de rencontre que PokeAPI n'a qu'en anglais sont traduites par `scripts/conditions_fr.py`.

## Ma collection

Dans la liste, choisissez un jeu : une barre montre la progression (« 12 / 151 attrapés »), le filtre
« il me manque » liste ce qu'il reste à attraper, et la Poké Ball de chaque carte marque un Pokémon.
Sur la fiche, la case « Je l'ai attrapé dans ce jeu » fait de même. La collection est gardée sur
l'appareil (`localStorage`) ; « Sauvegarder » et « Restaurer » l'exportent en fichier JSON.

## Pages Attaque, Talent et Lieu

Les noms d'attaques, de talents et de lieux de la fiche mènent à leur page :
- **Attaque** (`#/attaque/<id>`) : caractéristiques, description et Pokémon qui l'apprennent dans le jeu choisi
  (par niveau, CT/CS, reproduction, tuteur) ;
- **Talent** (`#/talent/<id>`) : description et Pokémon qui l'ont (normal ou caché) ;
- **Lieu** (`#/lieu/<id>`) : carte et Pokémon sauvages du lieu dans le jeu choisi.

Leurs index inverses (`data/learn/`, `data/places/`, `data/ability_users.json`) sont produits par
`scripts/build_index.py`, à lancer après les autres scripts.

## Carte des rencontres

`#/carte/<jeu>/<lieu>` (`js/carte.js`) : on touche une route, une ville ou une grotte, et le panneau liste les
Pokémon sauvages par méthode, du plus fréquent au plus rare. Les jeux de PokeAPI lisent `data/places/`.
Émeraude Stinj lit `data/stinj/carte.json` (`scripts/build_rom_map.py`) : taux par étage, par salle et par case
des îles, nombre moyen de pas entre deux rencontres (`encounter_rate` de la ROM, à pied, sans objet ni talent), rencontres
uniques à part. Une zone passe au vert quand tous ses Pokémon sont cochés dans la collection.

## Plans des étages

`js/plans.js` et `css/plans.css`, utilisés par Carte, Lieu et Soluces : un vrai plan par étage, du plus haut au plus bas, avec
les Pokémon de l'étage (Carte), les objets et les passages. Un passage porte le même numéro des deux côtés ; le toucher
mène à l'autre étage, au point d'arrivée. `#/carte/<jeu>/<lieu>/<étage>` ouvre directement un étage.

`scripts/build_plans.py` écrit `data/plans/<groupe>.json` et `assets/plans/` (format en tête du script) :

- Escaliers et portes : un numéro, le même des deux côtés. Téléporteurs : un repère chacun (T1, T2…), et la liste dit où chacun envoie ;
  le toucher dessine le trajet. Trous : le point de chute porte leur numéro en creux.
- Chemins pas à pas (Planque Aqua) : `ROUTES` dans `build_plans.py`, calculés sur les cartes du jeu.
- Routes et extérieurs : `ground_floors` dans `build_plans.py` (Hoenn, îles de la ROM, Kanto et Îles Sevii) ; les cartes voisines d'un même lieu
  sont assemblées, portes en lettres (`d`), sorties en flèches (`g`), lien vers le lieu d'arrivée. Villes : celles des îles et celles de Kanto où il faut Coupe ou Éclate-Roc.
- Obstacles (Force, Éclate-Roc, Coupe, Cascade) : lus dans les cartes du jeu et dessinés sur le plan avec leurs vraies images ; les rochers qui tombent d'un étage au-dessus ne sont pas montrés à l'arrivée.
- Émeraude Stinj, Émeraude, Rubis/Saphir (en partie) et Rouge Feu/Vert Feuille : images et passages lus dans le code de la ROM.
- Autres jeux : images de [Poképédia](https://www.pokepedia.fr/), sans passages numérotés. Elles ne sont gardées hors ligne
  qu'une fois affichées, « En local » ne les télécharge pas. Les jeux sans vrai plan sur Poképédia n'en ont pas.

Les noms d'étages suivent l'usage français (`scripts/zones_fr.py`) : « 1F » est le RDC, « 2F » le 1er étage.

## Objets

`#/objets` (`js/objets.js`) : les objets de chaque jeu, avec prix d'achat et de revente, à filtrer par catégorie et à
trier par prix. `#/objet/<clé>` : la fiche d'un objet, avec jeu par jeu le prix, les lieux, l'effet et les Pokémon sauvages
qui le tiennent. Les pages Lieu montrent aussi les boutiques de la ROM.

- Jeux officiels : `scripts/build_items.py` lit les pages de [Poképédia](https://www.pokepedia.fr/) (prix, lieux, effet ; textes
  sous licence [CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/deed.fr), lien sur chaque fiche) et
  PokeAPI (noms, descriptions, objets tenus) et écrit `data/items/`.
- Émeraude Stinj : `scripts/build_rom_items.py` lit le code de la ROM (boutiques, distributeurs, échanges, Points de Combat,
  arbres à Baies, Ramassage…) et écrit `data/stinj/objets.json`. À lancer après `build_items.py` et `build_rom_guide.py`.

Un prix absent de Poképédia est affiché « Non renseigné ».

## Soluces

`#/soluces/<jeu>/<chapitre>` (`js/soluces.js`, `css/soluces.css`) : le chemin de chaque jeu, avec étapes à cocher (gardées sur
l'appareil), carte des lieux du chapitre et équipes des Champions, des rivaux et de la Ligue. Les pages Lieu renvoient aux
chapitres qui y passent. Jeux couverts : Émeraude Stinj, les jeux
principaux des générations 1 à 9, Colosseum et XD.

- Textes écrits à la main dans `scripts/soluces/*.txt`, un fichier par région. Le format est décrit en tête de
  `scripts/build_soluces.py`, qui écrit `data/soluces/` et s'arrête si un lieu, un Pokémon, un objet ou un dresseur est introuvable.
- Équipes : pages de [Poképédia](https://www.pokepedia.fr/) (licence
  [CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/deed.fr)) pour les jeux officiels, code de la ROM
  (`data/stinj/trainers.json`) pour Émeraude Stinj.
- Une étape dont le texte change est à recocher : son numéro est calculé à partir du titre du chapitre et du texte.

## Design

Design « Stinj », d'après le graffeur de la ROM perso : verts et crème de sa tenue, rose
« bombe de peinture » et vert fluo, blocs façon autocollants, coulures sous l'en-tête. Les couleurs
sont des variables en tête de `css/style.css`. Polices hébergées dans `assets/fonts/` :
Permanent Marker (licence Apache 2.0) et Rubik (licence SIL OFL).

## Outils et guide de la ROM

- `js/tools.js` : comparateur (`#/comparer/6/26f10100`, le `f` désigne une forme), équipe par jeu
  (`#/equipe`, gardée sur l'appareil) et calculateur de statistiques et de dégâts (`#/calcul`,
  règles des jeux récents, qui sont celles de la ROM).
- `js/rom.js` : dresseurs, objets et échanges d'Émeraude Stinj (`#/rom`), aussi affichés sur les
  pages Lieu. Les données `data/stinj/*.json` sont lues dans le code de la ROM.
- Prof. Seko (`#/rom/seko`) : ses cadeaux selon le nombre de Pokémon attrapés, comparés à la collection. Les cadeaux cochés
  « reçus » restent sur l'appareil. `data/stinj/seko.json` est écrit par `scripts/build_rom_items.py`.

Après une mise à jour de la ROM, lancer dans cet ordre `update_rencontres.py`, `build_stinj.py`, `build_rom_map.py`, `build_rom_guide.py`,
`build_rom_items.py` (mêmes arguments), `build_index.py`, `build_plans.py /chemin/vers/PkmnEmeraude` puis `build_soluces.py`, et augmenter `APP_VERSION` dans `version.js`.
