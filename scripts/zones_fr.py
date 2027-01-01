#!/usr/bin/env python3
"""Noms français des sous-zones d'un lieu (« b1f left » -> « 1er sous-sol · gauche »).

    python3 scripts/zones_fr.py     # traduit data/locations.json sur place (peut être relancé)

PokeAPI ne donne ces noms qu'en anglais. build_data.py s'en sert aussi.
Étages à la française : « 1F » est le rez-de-chaussée, « 2F » le 1er étage, « B1F » le 1er sous-sol.
"""
import json
import re
from pathlib import Path


def floor_name(n):
    """0 -> RDC, 1 -> 1er étage, -2 -> 2e sous-sol."""
    return "RDC" if n == 0 else f"{abs(n)}{'er' if abs(n) == 1 else 'e'} {'étage' if n > 0 else 'sous-sol'}"


def floor_number(text):
    """Étage écrit dans un nom français, ou None."""
    m = re.match(r"(\d+)er? (étage|sous-sol)", text)
    if m:
        return int(m[1]) * (1 if m[2] == "étage" else -1)
    return 0 if re.match(r"RDC\b", text) else None


NAMES = {
    "main": "Zone principale", "2": "Zone 2", "3": "Zone 3", "": "", "all s": "Toute la zone", "inside": "Intérieur", "outside": "Extérieur",
    "exterior": "Extérieur", "entrance": "Entrée", "inner": "Intérieur", "outer": "Extérieur", "summit": "Sommet", "top": "Sommet", "apex": "Sommet",
    "roof": "Toit", "peak": "Cime", "base": "Pied du mont", "crater": "Cratère", "cave": "Grotte", "cavern": "Caverne", "back": "Arrière-salle",
    "backsmall room": "Arrière-salle · petite salle", "waterfall": "Cascade", "forest": "Forêt", "forest cave": "Grotte de la forêt", "lobby": "Accueil",
    "mountainside": "Flanc de la montagne", "north": "Nord", "south": "Sud", "east": "Est", "west": "Ouest", "center": "Centre", "middle": "Centre",
    "northeast": "Nord-est", "northwest": "Nord-ouest", "southwest": "Sud-ouest", "se": "Sud-est", "sw": "Sud-ouest",
    "neacro bike": "Nord-est (Vélo Cross)", "nwmach bike": "Nord-ouest (Vélo Course)", "expansion north": "Extension nord", "expansion south": "Extension sud",
    "1 east": "Zone 1 (est)", "2 north": "Zone 2 (nord)", "3 west": "Zone 3 (ouest)", "low tide": "Marée basse", "high tide": "Marée haute",
    "upper cave": "Partie haute", "lower cave": "Partie basse", "blackthorn city entrance": "Côté Ébènelle", "violet city entrance": "Côté Mauville",
    "castelia sewers entrance": "Côté Égouts de Volucité", "pwt entrance": "Côté PWT", "relic castle entrance": "Côté Château Enfoui",
    "rumination field": "Clairière Réflexion", "abandoned site": "Site abandonné", "across bridge": "Après le pont", "aether house": "Maison Æther",
    "after galactic intervention": "Après l'attaque de la Team Galaxie", "before galactic intervention": "Avant l'attaque de la Team Galaxie",
    "before pillar 1": "Avant le pilier 1", "between pillars 1 and 2": "Entre les piliers 1 et 2", "between pillars 2 and 3": "Entre les piliers 2 et 3",
    "after pillar 3": "Après le pilier 3", "1f cave behind team rocket": "RDC · grotte derrière la Team Rocket", "1f from exterior": "RDC · depuis l'extérieur",
    "1f top": "RDC · partie haute", "1f unknown room": "RDC · salle non précisée", "b1f 3f": "Du 1er sous-sol au 2e étage", "silph co 7f": "Sylphe SARL · 6e étage",
    "silph co": "Sylphe SARL", "fighting dojo": "Dojo", "prize corner": "Comptoir des lots", "celadon mansion": "Résidence", "cinnabar lab": "Laboratoire",
    "game corner": "Casino", "department store 5f": "Centre commercial · 4e étage", "bills house": "Maison de Léo", "north gate": "Poste nord",
    "west gate": "Poste ouest", "south gate": "Poste sud", "pokemon center": "Centre Pokémon", "poke mart": "Boutique Pokémon", "gym": "Arène",
    "ss anne dock": "Quai de l'Océane", "magnet train station": "Gare du Train Magnet", "pewter museum of science": "Musée des Sciences",
    "mt moon square": "Aire de repos", "weather institute": "Centre Météo", "stevens house": "Maison de Pierre", "underwater": "Sous l'eau",
    "north oras": "Nord", "south oras": "Sud", "contest hall": "Salle des Concours", "victory road gate": "Poste de la Route Victoire",
    "nacrene museum": "Musée", "dyes house": "Maison", "hidden grotto": "Trouée cachée", "0 9 different unown caught": "Moins de 10 Zarbi différents attrapés",
    "10 25 different unown caught": "10 à 25 Zarbi différents attrapés", "26 plus different unown caught": "26 Zarbi différents ou plus attrapés",
    "exterior blizzard": "Extérieur · blizzard", "exterior snowfall": "Extérieur · neige", "heatran chamber": "Salle de Heatran", "dining room": "Salle à manger",
    "eterna condominiums": "Résidence", "island house": "Maison de l'île", "oreburgh mining museum": "Musée Minier", "north west house": "Maison nord-ouest",
    "southwest house": "Maison sud-ouest", "manias house": "Maison de l'amateur de Pokémon", "kirks house": "Maison de Kirk", "inside b1f": "Intérieur · 1er sous-sol",
    "inside exit": "Intérieur · sortie", "inside cave": "Dans la grotte", "cave gate": "Porte de la grotte", "item rooms": "Salles à objets",
    "kyogre room": "Salle de Kyogre", "groundon room": "Salle de Groudon", "rayquaza room": "Salle de Rayquaza", "throne room": "Salle du trône",
    "zygardes chamber": "Salle de Zygarde", "farthest hollow": "Cratère intérieur", "totems den": "Antre du Dominant", "east cave": "Grotte est",
    "hauoli outskirts": "Périphérie d'Ekaeka", "trainers school": "École de Dresseurs", "shopping district": "Quartier commerçant", "beachfront": "Front de mer",
    "outer cape": "Cap", "fossil restoration center": "Centre de restauration des Fossiles", "huntail boat": "Bateau", "trial site": "Site de l'épreuve",
    "elite four defeated": "Après la Ligue", "poni island reached": "Après l'arrivée à Poni", "ulaula island reached": "Après l'arrivée à Ula-Ula",
    "circhester bay": "Baie de Ludester", "outer spikemuth": "Abords de Smashings", "steamdrift way": "Chemin des vapeurs", "leons room": "Chambre de Tarak",
    "deep": "Profondeurs", "near station": "Près de la gare", "lake": "Lac", "lakeside": "Bord du lac", "stadium": "Stade", "stadium outside": "Abords du stade",
    "colosseum": "Colosseum", "deep colosseum": "Colosseum souterrain", "duel square": "Place des Duels", "dukings house": "Maison de Duking",
    "mayors house": "Maison du maire", "police station": "Commissariat", "subway": "Métro", "tv studio": "Studio de télévision", "south sewers": "Égouts sud",
    "east exit": "Sortie est", "west exit": "Sortie ouest", "south exit": "Sortie sud", "mirors hideout": "Repaire de Bouledisco", "card e room": "Salle Carte-e",
    "prestige precept center": "Centre de Formation", "bf1 post sewers": "1er sous-sol · après les égouts", "tower summit": "Sommet de la tour",
    "lighthouse top": "Sommet du phare", "lighthouse basement": "Sous-sol du phare", "surf association": "Association de Surf", "game freak hq 1f": "Game Freak · RDC",
    "dome exterior": "Dôme · extérieur", "dome 1f": "Dôme · RDC", "dome 2f": "Dôme · 1er étage", "dome bf1": "Dôme · 1er sous-sol", "relic forest": "Forêt ancienne",
    "desert": "Désert", "marshland": "Marais", "meadow": "Prairie", "mountain": "Montagne", "plains": "Plaine", "rocky beach": "Plage rocheuse",
    "savannah": "Savane", "swamp": "Marécage", "wasteland": "Lande", "wetland": "Zone humide", "oasis": "Oasis", "cliff": "Falaise", "crag": "Rocher",
    "ultra crater": "Ultra-Cratère", "ultra deep sea": "Ultra-Abysses", "ultra desert": "Ultra-Désert", "ultra forest": "Ultra-Forêt", "ultra jungle": "Ultra-Jungle",
    "ultra plant": "Ultra-Centrale", "ultra ruin": "Ultra-Ruines", "ultra space wilds cave": "Ultra-Dimension · grotte", "ultra space wilds cliff": "Ultra-Dimension · falaise",
    "ultra space wilds rocky": "Ultra-Dimension · rochers", "ultra space wilds water": "Ultra-Dimension · eau",
    "bug": "Insecte", "dark": "Ténèbres", "dragon": "Dragon", "electric": "Électrik", "fairy": "Fée", "fighting": "Combat", "fire": "Feu", "flying": "Vol",
    "ghost": "Spectre", "grass": "Plante", "ground": "Sol", "ice": "Glace", "normal": "Normal", "poison": "Poison", "psychic": "Psy", "rock": "Roche",
    "steel": "Acier", "water": "Eau",
    "hidden grotto shrine": "Trouée cachée · sanctuaire", "hidden grotto stairs": "Trouée cachée · escalier", "hidden grotto pond": "Trouée cachée · étang",
    "hidden grotto dark grass": "Trouée cachée · herbes sombres", "hidden grotto giant chasm": "Trouée cachée · côté Grotte Cyclopéenne",
    "hidden grotto inner": "Trouée cachée · intérieur", "hidden grotto outer": "Trouée cachée · extérieur",
    "hidden grotto mistralton cave": "Trouée cachée · côté Grotte Parsemille", "hidden grotto near youngster": "Trouée cachée · près du Gamin",
    "hidden grotto near pokemon breeder": "Trouée cachée · près de l'Éleveur",
    # ROM (noms des cartes du jeu)
    "StevensRoom": "Salle de Pierre", "Entrance": "Entrée", "Exterior": "Extérieur", "Summit": "Sommet",
}
ROOM = {"left": "gauche", "right": "droite", "small": "petite salle", "small room": "petite salle", "middle room": "salle du milieu", "left room": "salle de gauche",
        "right room": "salle de droite", "leftmost room": "salle tout à gauche", "rightmost room": "salle tout à droite", "private room": "chambre privée", "from exterior": "depuis l'extérieur"}
CITIES = {
    "route 104": "Route 104", "west of rustburo": "ouest de Mérouville", "west of dewford town": "ouest de Myokara", "east of mossdeep": "est d'Algatia",
    "north of mossdeep": "nord d'Algatia", "north of lilycove": "nord de Nénucrique", "north of fallarbor": "nord d'Autéquia", "north of fortree": "nord de Cimetronelle",
    "south of pacifidlog": "sud de Pacifiville", "east of shoal cave": "est de la Grotte Tréfonds"}
TOWARDS = {"celestic town": "Célestia", "eterna city": "Vestigion", "pastoria city": "Verchamps", "floaroma town": "Floraville", "hearthome city": "Unionpolis",
           "pewter city": "Argenta", "jubilife city": "Féli-Cité", "solaceon town": "Bonville", "viridian city": "Jadielle"}
COMPASS = {"north": "nord", "south": "sud", "east": "est", "west": "ouest", "north east": "nord-est", "south east": "sud-est"}


def zone_fr(sub):
    """Nom français d'une sous-zone ; un nom inconnu ou déjà traduit est rendu tel quel."""
    s = re.sub(r"\s+", " ", sub).strip()
    if s in NAMES:
        return NAMES[s]
    if s in CITIES:
        return CITIES[s][:1].upper() + CITIES[s][1:]
    m = re.fullmatch(r"(?:(b)f?(\d+)f?|(\d+)f)(?: ?(.+))?", s, re.I)
    if m:
        name = floor_name(-int(m[2]) if m[1] else int(m[3]) - 1)
        rest = m[4] or ""
        r = re.fullmatch(r"route (\d+)", rest)
        rest = f"côté Route {r[1]}" if r else f"salle {rest.upper()}" if re.fullmatch("[a-e]", rest) else ROOM.get(rest, rest)
        return f"{name} · {rest}" if rest else name
    for pattern, out in ((r"room ?(\d+)", "Salle {}"), (r"pillar (\d)", "Pilier {}"), (r"unknown (\d+)", "Salle non précisée (n° {})"),
                         (r"route (\d+)", "Route {}"), (r"salle ?(\d+)", "Salle {}")):
        m = re.fullmatch(pattern, s, re.I)
        if m:
            return out.format(m[1])
    m = re.fullmatch(r"(north|south|east|west) towards (.+)", s)
    if m and m[2] in TOWARDS:
        return f"Partie {COMPASS[m[1]]}, vers {TOWARDS[m[2]]}"
    m = re.fullmatch(r"(north east|south east|north|south|east|west) of route (\d+)", s)
    if m:
        where = COMPASS[m[1]]
        return f"{where[:1].upper()}{where[1:]} de la Route {m[2]}"
    m = re.fullmatch(r"max den ([a-z])", s)
    if m:
        return f"Antre {m[1].upper()}"
    m = re.fullmatch(r"(?:interior|dark grass) ([a-d])", s)
    if m:
        return f"Intérieur {m[1].upper()}"
    return f"Zone {s.upper()}" if re.fullmatch("[a-i]|[1-9]", s) else sub


def main():
    path = Path(__file__).resolve().parent.parent / "data" / "locations.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    for a in data["areas"].values():
        a[1] = zone_fr(a[1])
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return data


if __name__ == "__main__":
    main()
