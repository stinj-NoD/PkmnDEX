"""Traduction des conditions de rencontre que PokeAPI n'a qu'en anglais.

translate(nom, species_fr, items_fr) renvoie le texte français, ou None si la
condition n'est pas reconnue (on garde alors le nom anglais de PokeAPI).
"""
import re

WEATHER = {
    "normal": "Par temps normal", "overcast": "Par temps couvert", "raining": "Sous la pluie",
    "thunderstorm": "Pendant un orage", "snowing": "Sous la neige", "snowstorm": "Pendant une tempête de neige",
    "sandstorm": "Pendant une tempête de sable", "intense-sun": "Sous un soleil intense", "fog": "Par temps de brouillard",
}
BLOCKS = {"plains": "Plaine", "forest": "Forêt", "peak": "Montagne", "water": "Eau"}
BERRY = {"red": "rouge", "blue": "bleu", "purple": "violet", "green": "vert", "yellow": "jaune", "pink": "rose"}
FIXED = {
    "other-caught-articuno": "Après avoir capturé Artikodin",
    "other-caught-zapdos": "Après avoir capturé Électhor",
    "other-caught-moltres": "Après avoir capturé Sulfura",
    "trade-togepi-or-togetic": "Donner Togepi ou Togetic en échange",
    "trade-any-pokemon": "Donner n'importe quel Pokémon en échange",
    "story-progress-catch-all-shadow-pokemon": "Capturer les 82 Pokémon Obscurs : Miror B. apparaît à Gateon avec un Dracolosse Obscur",
    "other-complete-mt-battle": "Terminer le Mont Combat pour recevoir un Pokémon en cadeau",
    "great-marsh-daily-slot-none": "Grand Marais, Pokémon du jour : non",
    "story-progress-before-national-dex": "Avant le Pokédex National",
    "story-progress-before-hall-of-fame": "Avant d'entrer au Panthéon",
    "honey-tree-group-a": "Arbre à Miel, groupe A (70 % sur un arbre normal, 20 % sur un arbre à Goinfrex)",
    "honey-tree-group-b": "Arbre à Miel, groupe B (20 % sur un arbre normal, 70 % sur un arbre à Goinfrex)",
    "honey-tree-group-c": "Arbre à Miel, groupe C (0 % sur un arbre normal, 1 % sur un arbre à Goinfrex)",
    "headbutt-tree-common": "Arbre à Coup d'Boule (courant)",
    "headbutt-tree-rare": "Arbre à Coup d'Boule (rare)",
    "headbutt-tree-secret": "Arbre à Coup d'Boule (secret)",
    "backlot-not-mentioned": "Le propriétaire du Manoir n'a parlé d'aucun Pokémon",
    "backlot-mentioned": "Le propriétaire du Manoir a vu ce Pokémon dans son jardin",
    "bug-catching-contest-no": "Hors du Concours de Capture d'Insectes",
    "bug-catching-contest-yes": "Pendant le Concours de Capture d'Insectes",
    "save-data-from-lets-go-pikachu": "Avoir une sauvegarde de Let's Go, Pikachu",
    "save-data-from-lets-go-eevee": "Avoir une sauvegarde de Let's Go, Évoli",
    "story-progress-master-dojo-complete-first-trial": "Réussir la première épreuve du Dojo Maître",
    "story-progress-master-dojo-complete-third-trial": "Réussir les trois épreuves du Dojo Maître",
    "story-progress-save-village-from-glastrier-spectrier": "Sauver Frimapic de Blizzeval ou Spectreval",
    "story-progress-catch-five-ultra-beasts": "Capturer 5 Ultra-Chimères dans les Expéditions Dynamax",
    "johto-safari-blocks-inactive": "Sans les blocs du Parc Safari",
    "other-giratina-not-caught-in-distortion-world": "Ne pas avoir capturé Giratina dans le Monde Distorsion",
    "other-find-50-cavern-footprints": "Trouver 50 empreintes de Caverne dans les Terres Enneigées de la Couronne",
    "other-find-50-grassland-footprints": "Trouver 50 empreintes de Prairie dans les Terres Enneigées de la Couronne",
    "other-find-50-iron-will-footprints": "Trouver 50 empreintes de Volonté de Fer dans les Terres Enneigées de la Couronne",
    "other-regirock-regice-registeel-regieleki-regidrago-in-party": "Avoir Regirock, Regice, Registeel, Regieleki et Regidrago dans l'équipe",
    "other-choose-regieleki-pattern": "Activer le motif de Regieleki dans les Ruines du Choix",
    "other-choose-regidrago-pattern": "Activer le motif de Regidrago dans les Ruines du Choix",
    "other-grow-iceroot-carrot": "Faire pousser une Carotte Givrée pour Sylveroy",
    "other-grow-shaderoot-carrot": "Faire pousser une Carotte Sombre pour Sylveroy",
    "other-talked-to-32-people": "Parler à au moins 32 personnes après avoir examiné la tombe du lac de Ballimere",
    "other-eat-curry-with-cobalion-terrakion-virizion": "Manger un curry sur l'île avec Cobaltium, Terrakium et Viridium dans l'équipe, après les avoir montrés à Sonia",
    "other-witness-galarian-bird-fight": "Assister au combat d'Artikodin, Électhor et Sulfura de Galar à la Colline Dynarbre",
    "max-den-rarity-common": "Raid Dynamax dans un antre au faible rayon rouge",
    "max-den-rarity-rare": "Raid Dynamax dans un antre au fort rayon violet",
    "max-den-rarity-special": "Raid Dynamax dans un antre au faible rayon rouge, après avoir lu les infos de la Zone Sauvage",
    "trash-can-type-daily": "Poubelle qui bouge (chaque jour)",
    "trash-can-type-tuesday": "Poubelle qui bouge (le mardi)",
    "trash-can-type-thursday": "Poubelle qui bouge (le jeudi)",
}
FORMS = {"galar": "de Galar", "alola": "d'Alola", "m": "♂", "f": "♀"}


def species_label(slug, species_fr):
    if slug in species_fr:
        return species_fr[slug]
    base, _, form = slug.rpartition("-")
    if base in species_fr and form in FORMS:
        return f"{species_fr[base]} {FORMS[form]}" if form in ("galar", "alola") else species_fr[base]
    return None


def translate(name, species_fr, items_fr):
    if name in FIXED:
        return FIXED[name]
    m = re.fullmatch(r"trade-(.+)", name)
    if m:
        label = species_label(m.group(1), species_fr)
        return f"Donner {label} en échange" if label else None
    m = re.fullmatch(r"coins-(\d+)", name)
    if m:
        return f"Avoir au moins {int(m.group(1)):,} jetons".replace(",", "\u202f")
    m = re.fullmatch(r"friend-safari-slot-(\d)", name)
    if m:
        return f"Safari des Amis, emplacement {m.group(1)}"
    m = re.fullmatch(r"item-(.+)", name)
    if m and m.group(1) in items_fr:
        return f"Avoir {items_fr[m.group(1)]} dans le Sac"
    m = re.fullmatch(r"great-marsh-daily-slot-(\d+)-of-32", name)
    if m:
        return f"Grand Marais, Pokémon du jour : {m.group(1)} chance{'s' if int(m.group(1)) > 1 else ''} sur 32"
    m = re.fullmatch(r"alolan-diglett-found-(\d+)", name)
    if m:
        return f"Avoir trouvé {m.group(1)} Taupiqueur d'Alola sur l'Isolarmure"
    m = re.fullmatch(r"starter-(.+)", name)
    if m and m.group(1) in species_fr:
        return f"Avoir choisi {species_fr[m.group(1)]} comme starter"
    m = re.fullmatch(r"weather-(.+)", name)
    if m and m.group(1) in WEATHER:
        return WEATHER[m.group(1)]
    m = re.fullmatch(r"johto-safari-blocks-(\w+)-min-(\d+)", name)
    if m and m.group(1) in BLOCKS:
        return f"Au moins {m.group(2)} points de blocs {BLOCKS[m.group(1)]} placés au Parc Safari"
    m = re.fullmatch(r"max-den-rating-(\d)-stars?", name)
    if m:
        return f"Raid Dynamax {m.group(1)} étoile{'s' if m.group(1) != '1' else ''}"
    m = re.fullmatch(r"berry-tree-type-(\w+)", name)
    if m and m.group(1) in BERRY:
        return f"Secouer un arbre à baies {BERRY[m.group(1)]}"
    return None
