"""Resorts to build, in the order the page lists them.

bbox: (south, west, north, east) to download.
base: the station a skier starts from.
view: compass turn of the opening view in degrees; 180 looks south.
demo: start and finish of the route shown first.
picks: a day built from runs that guides and skiers recommend. Each stop is a run or lift name with
       the reason in English and French; level is the hardest colour used to link them; ordered says
       whether the order comes from the sources (True) or from us (False).
clip: optional outline (lat, lon) of the resort's own ski area, for resorts joined to
      neighbours. Runs count when their midpoint is inside, lifts when both ends are.
"""
RESORTS = {
    "piau": {"name": "Piau-Engaly", "base": "Pic de Piau bottom", "demo": ("Campbielh top", "Engaly top"), "bbox": (42.755, 0.10, 42.815, 0.20),
             "view": 180, "area": ("Pyrenees", "Pyrénées"),
             "picks": {
                 "level": 3, "ordered": False,
                 "stops": [("Grande bleue", "The resort's signature descent, from the Pic de Piau across to Engaly.", "La descente de référence, du Pic de Piau jusqu’à l’Engaly."),
                           ("Ludette", "Recommended blue on the Engaly side.", "Bleue conseillée du côté de l’Engaly."),
                           ("Grives", "Another recommended blue on the Engaly side.", "Autre bleue conseillée du côté de l’Engaly."),
                           ("Badet", "A valley of its own, reached from the Campbielh chair.", "Vallon à part, accessible par le télésiège Campbielh.")],
                 "tip": ("Start early: skiers say the runs go into shade early, especially in December. Check the wind before going up to the Pic. For experts, the guide also picks out the black Mephisto.",
                         "Partez tôt : des skieurs signalent que les pistes passent vite à l’ombre, surtout en décembre. Vérifiez le vent avant de monter au Pic. Pour les experts, le guide cite aussi la noire Mephisto."),
                 "sources": [("guide-ski.fr", "https://guide-ski.fr/stations-de-ski-france/piau-engaly-hiver/"),
                             ("Skiinfo", "https://www.skiinfo.fr/pyrenees/piau-engaly/avis-commentaires.html")]},
             "note": ("The École lift is drawn straight between its two mapped stations because its line is missing from the map. The closed Hourc chairlift is left out.",
                      "La remontée École est tracée en ligne droite entre ses deux gares, car sa ligne manque sur la carte. Le télésiège du Hourc, fermé, n’est pas inclus.")},
    # Leaves out Châtel to the north and the Swiss side to the east.
    "avoriaz": {"name": "Avoriaz", "base": "Prodains Express 3S top", "demo": ("Ardent bottom", "Choucas top"),
                "bbox": (46.155, 6.725, 46.225, 6.825),
                "view": 0, "area": ("Northern Alps", "Alpes du Nord"),
                "picks": {
                    "level": 3, "ordered": False,
                    "stops": [("Jean Vuarnet", "Red from the top of Grandes Combes.", "Rouge depuis le sommet des Grandes Combes."),
                              ("Crôt", "Blue that follows on from Jean Vuarnet, towards the Prodains lift.", "Bleue dans la continuité de Jean Vuarnet, vers le Prodains Express."),
                              ("Bleue du Fornet", "Rolling blue, good for carving.", "Bleue vallonnée, idéale pour le carving."),
                              ("Bleue de Chavanette", "Picked by two guides: fast at the top, with a short steep finish.", "Citée par deux guides : rapide en haut, avec un final court et raide."),
                              ("Abricotine", "The longest descent in Avoriaz according to the tourist office, for all levels.", "La plus longue descente d’Avoriaz selon l’office de tourisme, pour tous les niveaux."),
                              ("Combe à Floret", "Winds through the trees below Prolays. Picked by two guides.", "Serpente entre les arbres sous Prolays. Citée par deux guides.")],
                    "tip": ("Experts can add the black Combe du Machon from Arare. The Swiss Wall is also famous, but it is outside this map.",
                            "Les experts peuvent ajouter la noire Combe du Machon depuis Arare. Le Mur suisse est aussi réputé, mais il est hors de cette carte."),
                    "sources": [("Avoriaz", "https://avoriaz.com/en/to-discover/blog/the-must-see-slopes-in-avoriaz"),
                                ("SeeAvoriaz", "https://www.seeavoriaz.com/ski-area/best"),
                                ("Ski Solutions", "https://www.skisolutions.com/blog/best-ski-runs-in-avoriaz")]},
                "note": ("Only the Avoriaz side of Portes du Soleil is included. The outline is approximate, and the links to Châtel and Switzerland are cut off at it.",
                         "Seul le secteur d’Avoriaz des Portes du Soleil est inclus. Son contour est approximatif, et les liaisons vers Châtel et la Suisse s’y arrêtent."),
                "clip": [(46.150, 6.70), (46.150, 6.790), (46.1640, 6.7990), (46.1734, 6.8060), (46.1829, 6.8150),
                         (46.1857, 6.8168), (46.1925, 6.8162), (46.2122, 6.8100), (46.2122, 6.785), (46.2160, 6.785), (46.2160, 6.70)]},
    # Leaves out Claviere and the rest of the Italian side.
    "montgenevre": {"name": "Montgenèvre", "base": "Chalvet bottom", "demo": ("Rocher Rouge top", "Observatoire top"),
                    "bbox": (44.895, 6.67, 44.965, 6.78),
                    "view": 90, "area": ("Southern Alps", "Alpes du Sud"),
                    "picks": {
                        "level": 3, "ordered": True,
                        "stops": [("Fournéous", "Start on the sunny Chalvet side.", "Commencez côté Chalvet, bien ensoleillé."),
                                  ("Chalvet", "Ski back down the Chalvet side.", "Redescendez côté Chalvet."),
                                  ("Observatoire", "Cross to Gondrans once the sun has warmed it, up to its high point.", "Passez aux Gondrans quand le soleil les a réchauffés, jusqu’au point haut."),
                                  ("Rocher de l'Aigle", "Keep this for fine weather, and skip it in wind. A review calls the lift new and fast.", "À garder pour le beau temps, à éviter par vent. Un avis juge la remontée récente et rapide."),
                                  ("Souréous", "The red the guide links with l'Aigle.", "La rouge que le guide associe à l’Aigle.")],
                        "tip": ("Experts can carry on down the black Les Rhodos. Lifts have changed since the main guide was written, so check the current map.",
                                "Les experts peuvent continuer par la noire Les Rhodos. Des remontées ont changé depuis l’article principal : vérifiez le plan à jour."),
                        "sources": [("The Good Life France", "https://www.thegoodlifefrance.com/why-montgenevre-offers-some-of-the-best-skiing-in-the-french-alps/"),
                                    ("Skiinfo", "https://www.skiinfo.fr/alpes-du-sud/montgenevre/avis-commentaires.html")]},
                    "note": ("Only the French side is included. The outline is approximate, and the runs down to Claviere in Italy show up as dead ends.",
                             "Seul le côté français est inclus. Le contour est approximatif, et les pistes qui descendent vers Claviere, en Italie, apparaissent comme des impasses."),
                    "clip": [(44.88, 6.69), (44.88, 6.7510), (44.9071, 6.7502), (44.9250, 6.7480), (44.9400, 6.7475), (44.97, 6.7475), (44.97, 6.69)]},
}
