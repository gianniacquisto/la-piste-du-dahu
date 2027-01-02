"""The tiles on the first page of skiing, and the ways to sort the list of mountains."""
import re
from pathlib import Path

SRC = (Path(__file__).resolve().parent.parent / "app" / "template.html").read_text()
line = lambda start: re.search(rf"^{re.escape(start)}.*$", SRC, re.M)[0]


def keys(name):
    """The entries of a table of functions such as const NAME={best:()=>…}."""
    return set(re.findall(r"[{,\n ](\w+):\(\)=>", re.search(rf"^const {name}=.*?\}};$", SRC, re.M | re.S)[0]))


def test_every_tile_has_a_name_a_gist_and_an_answer():
    answers = set(re.findall(r"^(\w+):\{t:\(\)=>", SRC, re.M))
    behind = re.findall(r"'(\w+)'", "".join(re.findall(r"\),\[('.*?)\]\]", line("const REST="))))
    shown = re.findall(r"'(\w+)'", "".join(re.findall(r"tiles\(([^)]*)\)", SRC)))
    assert len(behind) == len(set(behind)) >= 8 and not set(behind) & set(shown)
    for k in {*behind, *shown}:
        assert k in answers and k in keys("NAME") and k in keys("GIST"), k


def test_every_order_of_the_list_is_one_word_of_the_address():
    table = re.search(r"^const MEASURES=\{\n(.*?)\};$", SRC, re.M | re.S)[1]
    orders = re.findall(r"^(\w+):\[", table, re.M)
    assert orders[0] == "high" and {"km", "long", "walk", "signed"} <= set(orders)  # read() looks for 'by' and one of these
    assert all(re.fullmatch("[a-z]+", k) for k in orders)
