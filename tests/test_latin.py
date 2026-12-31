from skigraph.latin import latin, spell


def test_names_are_spelled_as_on_road_signs():
    assert spell("Железен мост - Плато") == "Zhelezen most - Plato" and spell("София") == "Sofia"
    assert spell("Панчићев врх", serbian=True) == "Pančićev vrh"
    assert spell("Αθηναϊκός 1") == "Athinaikos 1" and spell("ΕΥΡΩΠΗ") == "EVROPI" and spell("Μπουντούμι") == "Bountoumi"
    assert spell("Čučoriedky západ") == "Čučoriedky západ"


def test_a_spelling_in_osm_comes_first():
    assert latin({"name": "Ястребец", "name:en": "Yastrebetz"}, 23.6)["name"] == "Yastrebetz"
    assert latin({"name": "Панчићев врх"}, 20.8)["name"] == "Pančićev vrh"
    assert latin({"name": "Åre", "name:en": "Aare"}, 13)["name"] == "Åre"
