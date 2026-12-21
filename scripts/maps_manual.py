"""Cartes placées à la main pour les régions dont les données de carte des jeux
ne sont pas disponibles (5e génération et suivantes). Positions approximatives,
sur une grille où x va vers l'est et y vers le sud.

Chaque panneau : (nom, lieux, routes)
- lieux  : {clé PokeAPI: (x, y)} ; le type (ville, lieu) est déduit de la clé.
- routes : {clé PokeAPI: [point, point, ...]} ; un point est une clé de lieu ou un (x, y).
"""

UNOVA = [("Unys", {
    "nuvema-town": (27, 19), "accumula-town": (27, 15), "striaton-city": (23, 11), "dreamyard": (22, 9.5),
    "nacrene-city": (18, 13), "wellspring-cave": (20.5, 11.5), "pinwheel-forest": (15.5, 14),
    "castelia-city": (11, 16), "castelia-sewers": (10, 14.8), "relic-passage": (8.5, 15), "liberty-garden": (11.5, 20),
    "desert-resort": (9.5, 12), "relic-castle": (8, 12), "nimbasa-city": (11, 8.5), "strange-house": (8.5, 7.5),
    "driftveil-drawbridge": (6.5, 8.5), "driftveil-city": (4, 8.5), "cold-storage": (3, 10),
    "clay-tunnel": (6.5, 6.5), "iron-room": (7.3, 6), "underground-ruins": (6, 5.5),
    "chargestone-cave": (4, 5), "mistralton-cave": (1.8, 5.5), "rocky-mountain-room": (1.5, 6.5),
    "mistralton-city": (4, 3), "celestial-tower": (7, 1.8), "twist-mountain": (9.5, 3),
    "glacier-room": (9.5, 4.2), "icirrus-city": (12, 3), "dragonspiral-tower": (12, 1),
    "moor-of-icirrus": (12, 5.5), "opelucid-city": (19, 5), "unova-victory-road": (18, 2), "unova-victory-road-2": (19, 1.2),
    "trial-chamber": (17, 1.2), "guidance-chamber": (20, 1.8), "challengers-cave": (21, 3), "ns-castle": (16, 1.5),
    "village-bridge": (23, 5.5), "lacunosa-town": (25.5, 7.5), "giant-chasm": (25.5, 5),
    "undella-town": (28, 11.5), "undella-bay": (29.5, 13), "abundant-shrine": (24.5, 10.2),
    "black-city": (21.5, 9.8), "marvelous-bridge": (18, 9.8), "lostlorn-forest": (15, 7.5),
    "p2-laboratory": (26.5, 16), "humilau-city": (29, 4), "seaside-cave": (29.5, 9), "reversal-mountain": (23, 14.5),
    "lentimas-town": (2.5, 14.5), "aspertia-city": (1.5, 18), "floccesy-town": (4.5, 17), "floccesy-ranch": (4.5, 15.5),
    "nature-sanctuary": (6.5, 15.5), "virbank-city": (6, 20), "virbank-complex": (8, 20.5),
}, {
    "unova-route-1": ["nuvema-town", "accumula-town"], "unova-route-2": ["accumula-town", (27, 11), "striaton-city"],
    "unova-route-3": ["striaton-city", (21, 13), "nacrene-city"], "unova-route-4": ["castelia-city", (11, 12), "nimbasa-city"],
    "unova-route-5": ["nimbasa-city", "driftveil-drawbridge"], "unova-route-6": ["driftveil-city", (4, 6), "mistralton-city"],
    "unova-route-7": ["mistralton-city", (7, 3), "twist-mountain"], "unova-route-8": ["icirrus-city", (12, 6.5), (14, 6.5)],
    "unova-route-9": [(14, 6.5), (17, 6.5), "opelucid-city"], "unova-route-10": ["opelucid-city", (20.5, 3.5), "unova-victory-road"],
    "unova-route-11": ["opelucid-city", (21, 5.5), "village-bridge"], "unova-route-12": ["village-bridge", "lacunosa-town"],
    "unova-route-13": ["lacunosa-town", (28, 8.5), "undella-town"], "unova-route-14": ["undella-town", (25, 11.5), "black-city"],
    "unova-route-15": ["black-city", "marvelous-bridge"], "unova-route-16": ["marvelous-bridge", (13, 9.8), "nimbasa-city"],
    "unova-route-17": ["undella-bay", (28, 16)], "unova-route-18": [(28, 16), (25, 16.5)],
    "unova-route-19": ["aspertia-city", "floccesy-town"], "unova-route-20": ["floccesy-town", (6, 17.5), "virbank-city"],
    "unova-route-21": ["humilau-city", (30, 6), "seaside-cave"], "unova-route-22": ["humilau-city", (26, 3.5), "giant-chasm"],
    "unova-route-23": [(26, 3.5), (22, 2.5), "unova-victory-road"],
})]

KALOS = [("Kalos", {
    "vaniville-town": (17, 23), "aquacorde-town": (17, 21), "santalune-forest": (17, 18.5), "santalune-city": (17, 16),
    "lumiose-city": (15, 12), "team-flare-secret-hq": (15.8, 12.8), "camphrier-town": (10, 12.5),
    "parfum-palace": (9, 16), "kalos-berry-fields": (8, 11), "connecting-cave": (6.5, 13.5), "ambrette-town": (3.5, 15),
    "glittering-cave": (2.5, 12.5), "cyllage-city": (3.5, 10), "geosenge-town": (5, 6.5), "reflection-cave": (8, 5),
    "shalour-city": (10, 4), "tower-of-mastery": (10.5, 2.8), "sea-spirits-den": (7, 2), "coumarine-city": (15, 3),
    "azure-bay": (17, 1.5), "laverre-city": (21, 10), "lost-hotel": (21.5, 8.2), "dendemille-town": (23, 6),
    "frost-cavern": (25, 4), "anistar-city": (28, 7), "terminus-cave": (29, 12), "couriway-town": (27, 14),
    "snowbelle-city": (21, 16.5), "pokemon-village": (22.5, 18), "unknown-dungeon": (23.3, 18.8),
    "kalos-victory-road": (24.5, 20.5), "friend-safari": (26, 22),
}, {
    "kalos-route-2": ["aquacorde-town", "santalune-forest"], "kalos-route-3": ["santalune-forest", "santalune-city"],
    "kalos-route-4": ["santalune-city", (16, 14), "lumiose-city"], "kalos-route-5": ["lumiose-city", (12, 12.5), "camphrier-town"],
    "kalos-route-6": ["camphrier-town", (9.5, 14.5), "parfum-palace"], "kalos-route-7": ["camphrier-town", (8, 12.5), "connecting-cave"],
    "kalos-route-8": ["connecting-cave", (4.5, 13.5), "ambrette-town"], "kalos-route-9": ["ambrette-town", "glittering-cave"],
    "kalos-route-10": ["cyllage-city", (4, 8), "geosenge-town"], "kalos-route-11": ["geosenge-town", "reflection-cave"],
    "kalos-route-12": ["shalour-city", (13, 3), "coumarine-city"], "kalos-route-13": ["coumarine-city", (15, 8), "lumiose-city"],
    "kalos-route-14": ["lumiose-city", (19, 11), "laverre-city"], "kalos-route-15": ["laverre-city", "lost-hotel"],
    "kalos-route-16": ["lost-hotel", (22, 7), "dendemille-town"], "kalos-route-17": ["dendemille-town", (25, 5.5), "anistar-city"],
    "kalos-route-18": ["anistar-city", (28.5, 10), "couriway-town"], "kalos-route-19": ["couriway-town", (25, 15.5), "snowbelle-city"],
    "kalos-route-20": ["snowbelle-city", "pokemon-village"], "kalos-route-21": ["snowbelle-city", (23, 19), "kalos-victory-road"],
    "kalos-route-22": ["santalune-city", (13, 17), (11, 17.5)],
})]

ALOLA = [("Alola", {
    # Mele-Mele (nord-ouest)
    "iki-town": (5, 1), "hauoli-city": (4, 8), "hauoli-cemetery": (1.5, 5), "verdant-cavern": (2, 3),
    "melemele-meadow": (0.5, 0.5), "seaward-cave": (1, 2), "ten-carat-hill": (8.5, 4.5), "kalae-bay": (8, 1.5),
    "melemele-sea": (6, 10), "sandy-cave": (9.2, 2.6), "mahalo-trail": (6.2, 2.2), "ruins-of-conflict": (9.5, 6.5),
    # Akala (sud-est de Mele-Mele)
    "heahea-city": (13, 11), "heahea-beach": (12, 12), "dividing-peak-tunnel": (14, 9.8), "paniola-town": (15, 13),
    "paniola-ranch": (16, 12), "brooklet-hill": (18, 13.5), "royal-avenue": (14.5, 15.5), "thrifty-megamart": (15.5, 16),
    "wela-volcano-park": (12, 15), "lush-jungle": (13.5, 14), "konikoni-city": (13, 18.5), "memorial-hill": (11, 18),
    "akala-outskirts": (10, 18.5), "digletts-tunnel": (11.8, 17.2), "ruins-of-life": (15, 19.5), "hano-beach": (17.5, 16.5),
    "aether-paradise": (19, 7),
    # Ula-Ula (nord-est)
    "malie-city": (22, 7), "malie-garden": (23, 6), "ulaula-beach": (21.5, 8.5), "mount-hokulani": (23.5, 2.5),
    "mount-lanakila": (26, 1), "tapu-village": (27, 7.5), "blush-mountain": (25.5, 9.5), "haina-desert": (29, 11.5),
    "ruins-of-abundance": (29.8, 12.6), "ulaula-meadow": (28.5, 5.5), "po-town": (28, 4), "secluded-shore": (30, 8),
    "team-rockets-castle": (28.8, 3.2),
    # Poni (sud-ouest)
    "seafolk-village": (5, 14), "exeggutor-island": (8, 13.5), "poni-wilds": (3, 14.5), "ancient-poni-path": (3, 16),
    "poni-breaker-coast": (1.5, 17), "ruins-of-hope": (1, 15.5), "vast-poni-canyon": (5, 19), "altar-of-the-sunne": (5, 21),
    "altar-of-the-moone": (5.8, 21), "lake-of-the-sunne": (4.6, 22), "lake-of-the-moone": (6.2, 22),
    "poni-grove": (3, 19.5), "poni-plains": (2, 21), "poni-meadow": (7.5, 21.5), "resolution-cave": (1.5, 23),
    "poni-gauntlet": (4, 22.8),
}, {
    "alola-route-1": ["hauoli-city", (7, 7), (6, 3), "iki-town"], "alola-route-2": ["hauoli-city", (2, 6.5), "verdant-cavern"],
    "alola-route-3": ["verdant-cavern", (1, 1.5), "melemele-meadow"], "alola-route-4": ["heahea-city", "paniola-town"],
    "alola-route-5": ["paniola-town", "brooklet-hill"], "alola-route-6": ["paniola-town", "royal-avenue"],
    "alola-route-7": ["heahea-beach", (11.5, 14), "wela-volcano-park"], "alola-route-8": ["wela-volcano-park", (12.5, 17), "konikoni-city"],
    "alola-route-9": ["konikoni-city", (14.5, 18.5)], "alola-route-10": ["malie-city", (23, 4), "mount-hokulani"],
    "alola-route-11": ["malie-city", (24, 8.5)], "alola-route-12": [(24, 8.5), "blush-mountain"],
    "alola-route-13": ["blush-mountain", (28, 10.5), "haina-desert"], "alola-route-14": ["tapu-village", (29, 9.5)],
    "alola-route-15": ["tapu-village", (29.5, 7)], "alola-route-16": ["tapu-village", (27.5, 6)],
    "alola-route-17": [(27.5, 6), "po-town"],
})]

GALAR = [("Galar", {
    "postwick": (10, 31), "slumbering-weald": (7.5, 31), "wedgehurst": (10, 27.5),
    "meetup-spot": (10, 26), "rolling-fields": (8.5, 25), "dappled-grove": (6.5, 24.5), "watchtower-ruins": (7.5, 23.5),
    "east-lake-axewell": (12, 24), "west-lake-axewell": (9, 23.5), "axews-eye": (10.5, 23), "south-lake-miloch": (10, 21.8),
    "giants-seat": (12, 21.5), "north-lake-miloch": (10, 20.5), "motostoke-riverbank": (12.5, 19.8),
    "motostoke": (10, 18.5), "motostoke-outskirts": (11.5, 17.6), "galar-mine": (6.5, 17.5), "turffield": (3.5, 17),
    "hulbury": (15, 19), "galar-mine-no-2": (14, 17),
    "bridge-field": (10, 16), "stony-wilderness": (8, 15), "dusty-bowl": (11.5, 14.5), "giants-mirror": (8, 13.5),
    "giants-cap": (12.5, 13), "giants-foot": (7, 16.5), "hammerlocke-hills": (9, 12.5), "lake-of-outrage": (12.5, 11.5),
    "hammerlocke": (10, 10.5), "energy-plant": (10.8, 9.7), "stow-on-side": (4, 10), "glimwood-tangle": (3.5, 7.5),
    "ballonlea": (3, 5.5), "circhester": (14, 5.5), "spikemuth": (18, 7.5), "wyndon": (10, 1.5),
    "galar-battle-tower": (11, 1.2), "galar-wild-area-max-dens": (10, 19.8),
}, {
    "galar-route-1": ["postwick", (10, 29.5)], "galar-route-2": [(10, 29.5), (12, 29), (12.5, 27.5)],
    "galar-route-3": ["motostoke", (8, 18), "galar-mine"], "galar-route-4": ["galar-mine", (5, 17.5), "turffield"],
    "galar-route-5": ["turffield", (4, 19.5), (12, 20.5), "hulbury"], "galar-route-6": ["hammerlocke", (6, 10), "stow-on-side"],
    "galar-route-7": ["hammerlocke", (11.5, 8)], "galar-route-8": [(11.5, 8), (13.5, 7), "circhester"],
    "galar-route-9": ["circhester", (16, 6), "spikemuth"], "galar-route-10": ["hammerlocke", (10, 6), (10, 3), "wyndon"],
}), ("Île Solitaire de l'Armure", {
    "master-dojo": (6, 8), "fields-of-honor": (5, 9), "soothing-wetlands": (3.5, 9.5), "forest-of-focus": (4, 7),
    "challenge-beach": (2.5, 6), "brawlers-cave": (2, 4.5), "challenge-road": (3, 3), "loop-lagoon": (1.5, 2),
    "training-lowlands": (6, 5), "warm-up-tunnel": (7, 3.5), "potbottom-desert": (6.5, 1.5), "workout-sea": (9, 7),
    "stepping-stone-sea": (9.5, 4.5), "insular-sea": (9, 2), "honeycalm-sea": (8.5, 9.5), "honeycalm-island": (9.5, 9.5),
    "courageous-cavern": (4.8, 4), "isle-of-armor-caves": (3.5, 5),
}, {}), ("Terres Enneigées de la Couronne", {
    "freezington": (5, 9), "slippery-slope": (5, 10.5), "frostpoint-field": (3.5, 8.5), "giants-bed": (5.5, 7),
    "old-cemetery": (6.8, 6.5), "snowslide-slope": (7.5, 5), "tunnel-to-the-top": (5, 4), "path-to-the-peak": (5, 3),
    "crown-shrine": (5, 1.5), "frigid-sea": (2, 4), "three-point-pass": (8, 3.5), "ballimere-lake": (9.5, 5.5),
    "lakeside-cave": (10.5, 6.5), "dyna-tree-hill": (9, 7.5), "roaring-sea-caves": (2.5, 6.5), "galar-iceberg-ruins": (3, 2.5),
    "galar-iron-ruins": (9.5, 2.5), "galar-rock-peak-ruins": (7.5, 1.5), "split-decision-ruins": (8.5, 9),
    "max-lair": (2.5, 10),
}, {})]

REGIONS = {"unova": UNOVA, "kalos": KALOS, "alola": ALOLA, "galar": GALAR}
