"""Resorts to build, in the order the page lists them.

bbox: (south, west, north, east) to download.
base: the station a skier starts from.
view: compass turn of the opening view in degrees; 180 looks south.
demo: start and finish of the route shown first.
picks: a day built from runs that guides and skiers recommend. Each stop is a run or lift name with
       the reason in English and French; level is the hardest colour used to link them; ordered says
       whether the order comes from the sources (True) or from us (False).
wider: the linked area this resort belongs to, itself an entry here; the page offers a switch between them.
places: villages to name on the map. links: station pairs joined by a walk across a village.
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
    "avoriaz": {"name": "Avoriaz", "wider": "portesdusoleil", "base": "Prodains Express 3S top", "demo": ("Ardent bottom", "Choucas top"),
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
                    "tip": ("Experts can add the black Combe du Machon from Arare. The famous Swiss Wall is on the Portes du Soleil map.",
                            "Les experts peuvent ajouter la noire Combe du Machon depuis Arare. Le célèbre Mur suisse est sur la carte des Portes du Soleil."),
                    "sources": [("Avoriaz", "https://avoriaz.com/en/to-discover/blog/the-must-see-slopes-in-avoriaz"),
                                ("SeeAvoriaz", "https://www.seeavoriaz.com/ski-area/best"),
                                ("Ski Solutions", "https://www.skisolutions.com/blog/best-ski-runs-in-avoriaz")]},
                "note": ("This map stops at an approximate outline of Avoriaz. Switch to Portes du Soleil for Châtel, Morzine, Les Gets and Switzerland.",
                         "Cette carte s’arrête à un contour approximatif d’Avoriaz. Passez aux Portes du Soleil pour Châtel, Morzine, Les Gets et la Suisse."),
                "clip": [(46.150, 6.70), (46.150, 6.790), (46.1640, 6.7990), (46.1734, 6.8060), (46.1829, 6.8150),
                         (46.1857, 6.8168), (46.1925, 6.8162), (46.2122, 6.8100), (46.2122, 6.785), (46.2160, 6.785), (46.2160, 6.70)]},
    # Leaves out Claviere and the rest of the Italian side.
    "montgenevre": {"name": "Montgenèvre", "wider": "vialattea", "base": "Chalvet bottom", "demo": ("Rocher Rouge top", "Observatoire top"),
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
                    "note": ("This map stops at an approximate outline of the French side, so runs down to Claviere show up as dead ends. Switch to Via Lattea for the Italian side.",
                             "Cette carte s’arrête à un contour approximatif du côté français : les pistes vers Claviere y sont des impasses. Passez à la Via Lattea pour le côté italien."),
                    "clip": [(44.88, 6.69), (44.88, 6.7510), (44.9071, 6.7502), (44.9250, 6.7480), (44.9400, 6.7475), (44.97, 6.7475), (44.97, 6.69)]},
    "portesdusoleil": {
        "name": "Portes du Soleil", "base": "Prodains Express 3S top", "demo": ("Chavannes bottom", "Super-Châtel top"),
        "bbox": (46.12, 6.60, 46.36, 6.90), "view": 90, "area": ("France and Switzerland", "France et Suisse"),
        "links": [("Pléney bottom", "Super-Morzine bottom"), ("Corbeau bottom", "Morgins-Foilleuse bottom")],
        "places": {"Avoriaz": (46.191, 6.775), "Morzine": (46.180, 6.706), "Les Gets": (46.158, 6.669), "Châtel": (46.267, 6.841),
                   "Morgins": (46.238, 6.854), "Champoussin": (46.207, 6.866), "Les Crosets": (46.185, 6.835),
                   "Champéry": (46.175, 6.871), "Torgon": (46.306, 6.851), "La Chapelle": (46.292, 6.799)},
        "picks": {
            "level": 3, "ordered": True,
            "stops": [("Chaux Fleurie", "Leave Avoriaz through Les Lindarets, heading for Châtel.", "Quittez Avoriaz par les Lindarets, direction Châtel."),
                      ("Combes", "Wide, fast blues around Plaine Dranse, then up above Linga.", "Bleues larges et rapides vers Plaine Dranse, puis montée au-dessus du Linga."),
                      ("Gabelou", "The link across to the Super-Châtel side.", "La liaison vers le secteur Super-Châtel."),
                      ("Chalet Neuf 1", "Long drag lift to the Swiss border above Morgins.", "Long téléski jusqu’à la frontière suisse, au-dessus de Morgins."),
                      ("Morgins-Foilleuse", "Cross Morgins. Both guides suggest lunch at the top.", "Traversez Morgins. Les deux guides conseillent de déjeuner en haut."),
                      ("Bochasses", "On through Champoussin, with views of the Dents du Midi.", "Continuez par Champoussin, face aux Dents du Midi."),
                      ("Aiguille des Champeys", "Strong skiers with time to spare can repeat it on the black.", "Les bons skieurs en avance peuvent la refaire par la noire."),
                      ("Pointe de l'Au", "Down to Les Crosets. Check the time here: if it is late, take the Mossettes chair straight back to France.", "Descente vers Les Crosets. Regardez l’heure : s’il est tard, prenez le télésiège des Mossettes pour rentrer en France."),
                      ("Grand Conche", "The way back over to Avoriaz.", "Le retour vers Avoriaz.")],
            "tip": ("Start early: a guide allows about six hours without lunch for a moderate skier. Check the last lifts and which links are open. The Swiss Wall at Chavanette is for experts only.",
                    "Partez tôt : un guide compte environ six heures sans le déjeuner pour un skieur moyen. Vérifiez les dernières remontées et les liaisons ouvertes. Le Mur suisse, à Chavanette, est réservé aux experts."),
            "sources": [("SeeMorzine: the circuit", "https://www.seemorzine.com/ski-area/tour-of-and-portes-du-soleil-711705"),
                        ("SeeMorzine: via Morgins", "https://www.seemorzine.com/ski-area/the-portes-do-soleil-circuit-avoriaz-region-693835")]},
        "note": ("Morzine and Morgins are crossed on foot between their two sides. Areas with no link on snow are left out: Saint-Jean-d’Aulps, Abondance, Crêt Béni at La Chapelle, and Drouzin.",
                 "Morzine et Morgins se traversent à pied d’un versant à l’autre. Les secteurs sans liaison sur neige ne sont pas inclus : Saint-Jean-d’Aulps, Abondance, le Crêt Béni à La Chapelle et le Drouzin.")},
    "vialattea": {
        "name": "Via Lattea", "base": "Chalvet bottom", "demo": ("Chalvet bottom", "Sportinia top"),
        "bbox": (44.87, 6.67, 45.06, 6.95), "view": 0, "area": ("France and Italy", "France et Italie"),
        "places": {"Montgenèvre": (44.931, 6.724), "Claviere": (44.939, 6.751), "Cesana": (44.946, 6.797), "Sansicario": (44.967, 6.815),
                   "Sestriere": (44.957, 6.879), "Sauze d'Oulx": (45.026, 6.859), "Pragelato": (44.988, 6.918)},
        "picks": {
            "level": 3, "ordered": False,
            "stops": [("93", "From Colle Bercia above Claviere, down towards Cesana.", "Depuis le Colle Bercia, au-dessus de Claviere, vers Cesana."),
                      ("Soleil Boeuf - Roccia Rotonda", "Up through Sansicario towards Monte Fraiteve, the hub of the tour.", "Montée par Sansicario vers le Monte Fraiteve, pivot du tour."),
                      ("Gran Pista alta", "Through the larches from Sportinia, on the Sauze d’Oulx side.", "Entre les mélèzes depuis Sportinia, côté Sauze d’Oulx.")],
            "tip": ("This is a big day out, so keep a close eye on the last lifts home. The official Giro della Vialattea is on the back of the piste map. Experts can look for the black Olympic downhill from Fraiteve.",
                    "C’est une grosse journée : surveillez bien les dernières remontées du retour. Le Giro della Vialattea officiel figure au dos du plan des pistes. Les experts peuvent chercher la noire de la descente olympique, depuis le Fraiteve."),
            "sources": [("Skiresort", "https://www.skiresort.com/en/ski-resort/via-lattea-sestriere-sauze-doulx-san-sicario-claviere-montgenevre/slope-offering/"),
                        ("OnTheSnow", "https://www.onthesnow.co.uk/news/milky-way-ski-area/")]},
        "note": ("Covers Montgenèvre, Claviere, Cesana, Sansicario, Sestriere, Pragelato and Sauze d’Oulx. Italian runs often have a number for a name; alta and bassa mean upper and lower.",
                 "Couvre Montgenèvre, Claviere, Cesana, Sansicario, Sestriere, Pragelato et Sauze d’Oulx. Les pistes italiennes portent souvent un numéro ; alta et bassa signifient haute et basse.")},
}
