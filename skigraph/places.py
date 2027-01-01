"""The country and the mountain range of each area, by which the map of all areas can be narrowed. Both come from its label, `area` in resorts.py.

Each short name is also the word in the address, as in #map-france-alps, so it has no hyphen and is not the key of an area.
"""
from .resorts import RESORTS

COUNTRIES = {
    "andorra": ("Andorra", "Andorre"), "austria": ("Austria", "Autriche"), "bosnia": ("Bosnia and Herzegovina", "Bosnie-Herzégovine"),
    "bulgaria": ("Bulgaria", "Bulgarie"), "czechia": ("Czechia", "Tchéquie"), "finland": ("Finland", "Finlande"), "france": ("France", "France"),
    "germany": ("Germany", "Allemagne"), "italy": ("Italy", "Italie"), "norway": ("Norway", "Norvège"), "poland": ("Poland", "Pologne"),
    "romania": ("Romania", "Roumanie"), "scotland": ("Scotland", "Écosse"), "serbia": ("Serbia", "Serbie"), "slovakia": ("Slovakia", "Slovaquie"), "slovenia": ("Slovenia", "Slovénie"),
    "spain": ("Spain", "Espagne"), "sweden": ("Sweden", "Suède"), "switzerland": ("Switzerland", "Suisse")}
UNNAMED = {"Northern French Alps": "france", "Southern French Alps": "france", "Pyrenees": "france", "Spanish Pyrenees": "spain"}  # labels that leave the country out

# The name in both languages, then what the label of an area there contains. An area that matches none is in the Alps
RANGES = {
    "alps": (("Alps", "Alpes"), ()),
    "dolomites": (("Dolomites", "Dolomites"), ("Dolomites",)),
    "apennines": (("Apennines", "Apennins"), ("Abruzzo", "Emilia-Romagna", "Tuscany")),
    "blackforest": (("Black Forest", "Forêt-Noire"), ("Black Forest",)),
    "carpathians": (("Carpathians", "Carpates"), ("Tatra", "Beskids", "Carpathians")),
    "dinaric": (("Dinaric Alps", "Alpes dinariques"), ("Sarajevo",)),
    "fells": (("Finnish fells", "Fjells finlandais"), ("Finland",)),
    "jura": (("Jura", "Jura"), ("Jura",)),
    "kopaonikmountains": (("Kopaonik", "Kopaonik"), ("Kopaonik",)),
    "massifcentral": (("Massif Central", "Massif central"), ("Massif Central",)),
    "oremountains": (("Ore Mountains", "Monts Métallifères"), ("Ore Mountains",)),
    "pyrenees": (("Pyrenees", "Pyrénées"), ("Pyrenees",)),
    "rhodopes": (("Rila, Pirin and Rhodopes", "Rila, Pirin et Rhodopes"), ("Bulgaria",)),
    "rothaar": (("Rothaar Mountains", "Rothaargebirge"), ("Sauerland",)),
    "highlands": (("Scottish Highlands", "Highlands d’Écosse"), ("Scotland",)),
    "scandinavia": (("Scandinavian Mountains", "Alpes scandinaves"), ("Norway", "Sweden")),
    "nevada": (("Sierra Nevada", "Sierra Nevada"), ("Andalusia",)),
    "sudetes": (("Sudetes", "Sudètes"), ("Giant Mountains", "Kłodzko")),
    "vosges": (("Vosges", "Vosges"), ("Vosges",))}
WITHIN = {"dolomites": "alps"}  # a range that is part of another
ALSO = {"obereggen": "dolomites", "campiglio": "dolomites"}  # labelled by province


def lands(key):
    label = RESORTS[key]["area"][0]
    return [k for k, (name, _) in COUNTRIES.items() if name in label] or [UNNAMED[label]]


def ranges(key):
    label = RESORTS[key]["area"][0]
    r = ALSO.get(key) or next((k for k, (_, words) in RANGES.items() if any(w in label for w in words)), "alps")
    return [r, *([WITHIN[r]] if r in WITHIN else [])]


def names():
    """What the page calls those in use."""
    return dict(lands={k: v for k, v in COUNTRIES.items() if any(k in lands(a) for a in RESORTS)},
                ranges={k: v for k, (v, _) in RANGES.items() if any(k in ranges(a) for a in RESORTS)})
