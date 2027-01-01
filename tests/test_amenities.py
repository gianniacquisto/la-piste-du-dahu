"""Checks on the toilets, restaurants, bars and shops shown on the map."""
import inspect, json, re
import pytest
from skigraph import amenities as A
from skigraph.fetch import DATA, amenity_rows, nearby
from skigraph.resorts import RESORTS


def place(tmp_path, monkeypatch, *rows):
    (tmp_path / "raw" / "amenities").mkdir(parents=True)
    (tmp_path / "raw" / "amenities" / "x.json").write_text(json.dumps([dict(id=f"n{i}", **r) for i, r in enumerate(rows)]))
    monkeypatch.setattr(A, "DATA", tmp_path)
    return A.payload("x", lambda x, y: [x, y], [[[0, 0], [1000, 0]]], [[5000, 0]])


def test_by_the_pistes_or_in_the_resort(tmp_path, monkeypatch):
    rows = place(tmp_path, monkeypatch, dict(at=[500, 90], amenity="toilets"), dict(at=[5000, 100], amenity="bar", name="Top"),
                 dict(at=[500, 700], amenity="pub", name="Town"), dict(at=[500, 1100], amenity="cafe", name="Too far"))
    assert [(r[2], r[3], r[4]) for r in rows] == [(A.TOILETS, "", 1), (A.BAR, "Top", 1), (A.BAR, "Town", 0)]


def test_private_closed_and_double_ones_are_left_out(tmp_path, monkeypatch):
    rows = place(tmp_path, monkeypatch, dict(at=[1, 0], amenity="toilets", access="private"), dict(at=[1, 0], amenity="restaurant", name="Shut", opening_hours="closed"),
                 dict(at=[100, 0], amenity="restaurant", name="Chalet"), dict(at=[130, 0], tourism="alpine_hut", name="Chalet"),
                 dict(at=[900, 0], amenity="restaurant", name="Chalet"), dict(at=[300, 0], amenity="toilets", access="customers", fee="yes"))
    assert [(r[0], r[2]) for r in rows] == [(300, A.TOILETS), (100, A.RESTAURANT), (900, A.RESTAURANT)]
    assert rows[0][5] == dict(f=["fee", "own"])


def test_shops(tmp_path, monkeypatch):
    shops = [dict(shop="sports", name="Intersport"), dict(shop="sports", name="Chamois"), dict(shop="sports", name="Glisse", rental="ski;snowboard"), dict(shop="rental", name="Bikes", rental="mtb"),
             dict(shop="sports", name="Sport 2000", **{"ski:rental": "no"}), dict(shop="outdoor", name="Jackets"), dict(shop="supermarket", brand="Spar"), dict(shop="cheese", name="Coop"), dict(shop="bakery", name="Au pain"), dict(amenity="pharmacy", name="Centrale")]
    rows = {r[3]: r[2] for r in place(tmp_path, monkeypatch, *(dict(at=[100 * i, 0], **s) for i, s in enumerate(shops)))}
    assert rows == {"Intersport": A.RENTAL, "Chamois": A.SPORTS, "Glisse": A.RENTAL, "Sport 2000": A.SPORTS, "Spar": A.GROCERY, "Coop": A.FOOD, "Au pain": A.BAKERY, "Centrale": A.PHARMACY}


def test_ski_passes_and_cash(tmp_path, monkeypatch):
    lift, away = [5000, 50], [500, 300]
    spots = [dict(at=away, shop="ticket", name="Caisse forfaits"), dict(at=lift, shop="ticket"), dict(at=away, shop="ticket"), dict(at=lift, shop="ticket", name="Caisse luge"),
             dict(at=lift, shop="ticket", name="ÖBB Tickets"), dict(at=away, amenity="vending_machine", vending="ski_pass"), dict(at=away, amenity="vending_machine", vending="public_transport_tickets"),
             dict(at=[700, 0], amenity="vending_machine", vending="public_transport_tickets", operator="Arlberger Bergbahnen"), dict(at=lift, amenity="bank", name="Sparkasse", atm="yes", opening_hours="Mo 08:00-12:00"),
             dict(at=away, amenity="bank", name="No machine"), dict(at=away, amenity="atm", operator="BCV"), dict(at=away, name="Ski Pass Office"), dict(at=away, shop="ticket", name="Skidkort"), dict(at=away, shop="ticket", name="Caisse forfaits ski nordique"), dict(at=away, name="Skipass zones", information="map", tourism="information")]
    rows = place(tmp_path, monkeypatch, *spots)
    assert sorted((r[2], r[3], r[0]) for r in rows) == [(A.PASS, "", 5000), (A.PASS, "Caisse forfaits", 500), (A.PASS, "Ski Pass Office", 500), (A.PASS, "Skidkort", 500), (A.PASS_MACHINE, "", 500), (A.PASS_MACHINE, "", 700),
                                                       (A.CASH, "BCV", 500), (A.CASH, "Sparkasse", 5000)]
    assert next(r for r in rows if r[3] == "Sparkasse")[5] == {}


def test_ski_schools(tmp_path, monkeypatch):
    spots = [dict(amenity="ski_school", name="Oxygène"), dict(name="ESF"), dict(name="Scuola Sci Breuil"), dict(shop="rental", name="Skischule Corvara"), dict(amenity="bar", name="ESF Bar"),
             dict(name="Escuela Española de Esquí"), dict(name="Scuola Scienze"), dict(name="DAE - interno scuola sci"), dict(name="Skidskolan", office="yes"), dict(name="Schischule Reith", building="yes")]
    rows = {r[3]: (r[2], r[5]) for r in place(tmp_path, monkeypatch, *(dict(at=[100 * i, 0], **s) for i, s in enumerate(spots)))}
    assert [k for k, v in rows.items() if v[0] == A.SCHOOL] == sorted(["Oxygène", "ESF", "Scuola Sci Breuil", "Skischule Corvara", "Escuela Española de Esquí", "Skidskolan", "Schischule Reith"])
    assert rows["Skischule Corvara"][1] == dict(f=["hire"]) and not {"Scuola Scienze", "DAE - interno scuola sci"} & set(rows)


def test_what_is_told_of_a_restaurant(tmp_path, monkeypatch):
    t = {"cuisine": "pizza; regional;unheard_of", "outdoor_seating": "yes", "diet:vegan": "no", "reservation": "recommended", "payment:cards": "no", "toilets": "yes", "website:menu": "www.a.fr/menu"}
    assert place(tmp_path, monkeypatch, dict(at=[1, 0], amenity="restaurant", name="A", **t))[0][5] == dict(m="https://www.a.fr/menu", c=["pizza", "regional"], f=["out", "book", "loo", "cash"])


def test_the_page_has_words_for_all_of_it():
    page = (DATA.parent / "app" / "template.html").read_text()
    words = lambda name: set(re.findall(r"(\w+):\[", re.search(rf"const {name}={{(.*?)}};", page)[1]))
    assert words("CUISINE") == A.CUISINES
    assert words("PERK") == set(re.findall(r"\b(\w+)=", re.search(r"dict\((.*?)\)\.items", inspect.getsource(A.perks), re.S)[1]))


def test_names_in_latin_letters(tmp_path, monkeypatch):
    assert [r[3] for r in place(tmp_path, monkeypatch, dict(at=[1, 23], amenity="restaurant", name="Механа"))] == ["Mehana"]


def test_only_links_and_numbers_that_work():
    assert [A.web({"website": u}) for u in ("https://a.fr/x", "www.a.fr", "javascript:alert(1)", 'https://a.fr/"onclick')] == ["https://a.fr/x", "https://www.a.fr", "", ""]
    assert [A.phone({"phone": n}) for n in ("+33 4 79 00 00 00; +33 6", "04 79 00 00 00")] == ["+33 4 79 00 00 00", ""]


def test_a_building_counts_as_its_middle():
    rows = amenity_rows([dict(type="way", id=2, center=dict(lat=1, lon=1), tags=dict(amenity="bar", colour="red")), dict(type="node", id=1, lat=9, lon=9, tags=dict(amenity="bar"))], (0, 0, 2, 2))
    assert rows == [dict(id="w2", at=[1, 1], amenity="bar")]


@pytest.mark.parametrize("key", RESORTS)
def test_every_area_was_downloaded(key):
    rows, b = json.loads((DATA / "raw" / "amenities" / f"{key}.json").read_text()), nearby(key)
    assert rows and len({r["id"] for r in rows}) == len(rows)
    assert all(b[0] <= r["at"][0] <= b[2] and b[1] <= r["at"][1] <= b[3] for r in rows)
