"""Names in Latin letters. In Bulgaria, Serbia and Greece OSM has them in other alphabets, which most visitors can neither read nor type."""
import re, unicodedata

OTHER = re.compile("[\u0370-\u03ff\u1f00-\u1fff\u0400-\u04ff]")
NAMES = ("name", "piste:name", "ref", "piste:ref", "from", "to")
SERBIA = 22  # degrees east: areas with Cyrillic names west of here are Serbian or Bosnian, which have their own rules
SHARED = dict(zip("абвгдезиклмнопрстуфхь", [*"abvgdeziklmnoprstufh", ""]))
SERBIAN = SHARED | dict(zip("ђжјљњћцчџш", ("đ", "ž", "j", "lj", "nj", "ć", "c", "č", "dž", "š")))
BULGARIAN = SHARED | dict(zip("жйцчшщъюя", ("zh", "y", "ts", "ch", "sh", "sht", "a", "yu", "ya")))
GREEK = dict(zip("αβγδεζηθικλμνξοπρσςτυφχψω", ("a", "v", "g", "d", "e", "z", "i", "th", "i", "k", "l", "m", "n", "x", "o", "p", "r", "s", "s", "t", "y", "f", "ch", "ps", "o")))
PAIRS = [("ου", "ou"), ("γγ", "ng"), ("γξ", "nx"), ("γχ", "nch"), (r"\bμπ", "b"), ("([αεη])υ(?=[βγδζλμνραεηιουω])", r"\1v"), ("([αεη])υ", r"\1f")]


def spell(name, serbian=False):
    """The name letter by letter, as road signs do it."""
    if not name or not OTHER.search(name):
        return name
    if re.search("[\u0370-\u03ff\u1f00-\u1fff]", name):
        apart = "".join(c for c in unicodedata.normalize("NFD", name.replace("ΐ", "ι").replace("ϊ", "ι")) if not unicodedata.combining(c))
        for a, b in PAIRS:
            apart = re.sub(a, lambda m: (lambda s: s.upper() if m[0].isupper() and len(m[0]) > 1 else s.capitalize() if m[0][0].isupper() else s)(m.expand(b)), apart, flags=re.I)
        name, letters = apart, GREEK
    else:
        letters = SERBIAN if serbian else BULGARIAN
        if not serbian:
            name = re.sub(r"ия\b", "ia", name)
    out = []
    for i, c in enumerate(name):
        s = letters.get(c.lower(), c)
        near = name[i + 1:i + 2] or name[i - 1:i]
        out.append(s.upper() if c.isupper() and len(s) > 1 and near.isupper() else s.capitalize() if c.isupper() else s)
    return "".join(out)


def latin(tags, east):
    """tags with its names in Latin letters: the spelling given in OSM where there is one. east: about where it is, in degrees."""
    if not any(OTHER.search(tags.get(k, "")) for k in NAMES):
        return tags
    given = next((tags[k] for k in ("name:sr-Latn", "int_name", "name:en") if tags.get(k) and not OTHER.search(tags[k])), None)
    return {**tags, **{k: k == "name" and given or spell(tags[k], east < SERBIA) for k in NAMES if OTHER.search(tags.get(k, ""))}}
