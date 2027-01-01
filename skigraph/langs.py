"""The app in more languages than the two written in app/template.html.

Each text in the template is a call tr(English, French). At export every such call also gets a short id and the values inside its English text,
and docs/lang/<language>.js holds the translations by id, which the page loads when that language is chosen. A text with no translation shows in English.

The translations are in app/lang/<language>.json, by English text, with the values as {0}, {1}:
    {0}                 the value
    {0|route|routes}    one of the forms, by the number in value 0. The forms follow CATEGORIES for the language
    {1?some text|other} the first text if value 1 holds, else the second

The plain pages for search engines have theirs in app/lang/pages/, see pages.py.

    python -m skigraph.langs [language ...]     # lists the texts that have no translation yet, and the translations nothing uses
"""
import ast, hashlib, json, re, sys
from functools import cache
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent / "app" / "lang"
# The plural forms to give for each language, in this order, by the names in Intl.PluralRules. The last one also serves the rest
CATEGORIES = {"bg": "one other", "ca": "one other", "cs": "one few other", "da": "one other", "de": "one other", "el": "one other", "es": "one other", "et": "one other", "fi": "one other",
              "ga": "one two few many other", "hr": "one few other", "hu": "one other", "it": "one other", "lt": "one few other", "lv": "zero one other", "mt": "one two few many other", "nl": "one other", "no": "one other",
              "pl": "one few many", "pt": "one other", "ro": "one few other", "sk": "one few other", "sl": "one two few other", "sr": "one few other", "sv": "one other"}
CALL = re.compile(r"(?<![\w.$])tr\(")
REGEX = re.compile(r"/(?:\\.|\[(?:\\.|[^\]\\])*\]|[^/\\\n\[])+/[a-z]*")


def quoted(s, i):
    """Where the string that starts at i ends."""
    q = s[i]
    i += 1
    while s[i] != q:
        if s[i] == "\\":
            i += 2
        elif q == "`" and s.startswith("${", i):
            i = until(s, i + 2, "}") + 1
        else:
            i += 1
    return i + 1


def until(s, i, stops):
    """The first of these characters after i that is not inside a string, a regular expression or brackets."""
    depth = 0
    while True:
        c = s[i]
        if c in "'\"`":
            i = quoted(s, i)
            continue
        if not depth and c in stops:
            return i
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c == "/" and s[i - 1] in "(,=:[!&|?{};":
            m = REGEX.match(s, i)
            if m:
                i = m.end()
                continue
        i += 1


def plain(s):
    """The characters between the quotes of a string in the template."""
    return re.sub(r"\\(u([0-9a-f]{4})|.)", lambda m: chr(int(m[2], 16)) if m[2] else {"n": "\n"}.get(m[1], m[1]), s)


def text(code):
    """A string of the template as (its text with numbered values, the code of each value), or None if it is not a single string."""
    code = code.strip()
    if code[0] not in "'\"`" or quoted(code, 0) != len(code):
        return None
    if code[0] != "`":
        return plain(code[1:-1]), []
    values, out, i = [], "", 1

    def put(v):
        if v not in values:
            values.append(v)
        return values.index(v)
    while i < len(code) - 1:
        if not code.startswith("${", i):
            n = 2 if code[i] == "\\" else 1
            out += plain(code[i:i + n])
            i += n
            continue
        end = until(code, i + 2, "}")
        v = code[i + 2:end]
        ask = until(v + "?", 0, "?")
        pick = None
        if ask < len(v):
            mid = until(v, ask + 1, ":")
            pick = text(v[ask + 1:mid]), text(v[mid + 1:])
        if pick and all(p and not p[1] for p in pick):
            one = re.fullmatch(r"(.+?)===1", v[:ask])
            out += "{%d%s%s|%s}" % (put(one[1] if one else v[:ask]), "|" if one else "?", pick[0][0], pick[1][0])
        else:
            out += "{%d}" % put(v)
        i = end + 1
    return out, values


def ident(en):
    return hashlib.md5(en.encode()).hexdigest()[:5]


def calls(js):
    """Every tr() in the script: where its closing bracket is, and its English text with values, or None where the text comes from a table."""
    for m in CALL.finditer(js):
        mid = until(js, m.end(), ",)")
        if js[mid] == ",":
            yield until(js, mid + 1, ")"), text(js[m.end():mid])


def prepare(js):
    """The script with an id, and the values if any, added to each call."""
    add = [(end, f",'{ident(t[0])}'" + (f",()=>[{','.join(t[1])}]" if t[1] else "")) for end, t in calls(js) if t]
    for end, more in sorted(add, reverse=True):
        js = js[:end] + more + js[end:]
    return js


def table(js, name):
    """The English half of a table of pairs in the template, such as const PERK={out:['terrace','terrasse'],…}."""
    at = js.index(f"const {name}={{")
    return [plain(m[1]) for m in re.finditer(r":\['((?:\\.|[^'\\])*)','", js[at:until(js, at + len(name) + 7, ";")])]


TABLES = ("DAYS", "CUISINE", "PERK")
# The words that the build puts in the names of lifts and places (nm() in the template)
NAMES = ["Magic carpet", "bottom", "top", "Junction", "chair lift", "rope tow", "drag lift", "platter", "magic carpet", "lower", "upper", "gondola", "cable car", "funicular", "and"]
WHOLE = "Bosnia and Herzegovina"


def parts(label):
    """A label such as "Tyrol and Salzburg, Austria" in the pieces that are translated."""
    return [x for side in label.split(", ") for x in ([side] if side == WHOLE else side.split(" and "))]


def labels():
    """What the areas, countries and ranges are called."""
    from .places import names
    from .resorts import RESORTS
    return [c["area"][0] for c in RESORTS.values()], [v[0] for kind in names().values() for v in kind.values()]


def wanted(js):
    """Every English text to translate: those of the template in its order, then those that the page looks up by their text."""
    areas, others = labels()
    return list(dict.fromkeys(t[0] for _, t in calls(js) if t)), list(dict.fromkeys([*(x for n in TABLES for x in table(js, n)), *NAMES, *others, *(p for a in areas for p in parts(a))]))


TABLED = {"pages.py": ("COLOURS", "ONE", "GRADES", "RANKS"), "parts.py": (), "ranks.py": ("IN",)}


def page_wanted():
    """Every English text of the plain pages: the first part of each t(English, French), and those in the tables above."""
    out = []
    pair = lambda a: len(a) >= 2 and all(isinstance(x, ast.Constant) and isinstance(x.value, str) for x in a[:2])
    for file, tables in TABLED.items():
        tree = ast.parse((Path(__file__).parent / file).read_text())
        for x in ast.walk(tree):
            if isinstance(x, ast.Call) and getattr(x.func, "id", "") in ("t", "say") or isinstance(x, ast.Call) and isinstance(x.func, ast.Call):
                out += [x.args[0].value] if pair(x.args) else []
            elif isinstance(x, ast.Assign) and getattr(x.targets[0], "id", "") in tables:
                out += [y.elts[0].value for y in ast.walk(x.value) if isinstance(y, ast.Tuple) and pair(y.elts)]
    return list(dict.fromkeys(out))


@cache
def page_texts(lang):
    """The translations of the plain pages, and the parts of their addresses (WORDS in pages.py) as "addresses"."""
    return json.loads((HERE / "pages" / f"{lang}.json").read_text())


def plural(lang, n):
    """Which form a whole number takes, as its place in CATEGORIES. The same rules as Intl.PluralRules in the browser."""
    a, b = n % 10, n % 100
    few = 2 <= a <= 4 and not 12 <= b <= 14
    if lang in ("cs", "sk"):
        return 0 if n == 1 else 1 if 2 <= n <= 4 else 2
    if lang == "pl":
        return 0 if n == 1 else 1 if few else 2
    if lang == "hr":
        return 0 if a == 1 and b != 11 else 1 if few else 2
    if lang == "ro":
        return 0 if n == 1 else 1 if n == 0 or 1 <= b <= 19 else 2
    if lang == "sl":
        return {1: 0, 2: 1, 3: 2, 4: 2}.get(b, 3)
    if lang == "lt":
        return 2 if a == 0 or 11 <= b <= 19 else 0 if a == 1 else 1
    if lang == "lv":
        return 0 if a == 0 or 11 <= b <= 19 else 1 if a == 1 else 2
    return 0 if n == 1 or lang == "pt" and n == 0 else 1


def area(lang, label):
    """A label such as "Tyrol and Salzburg, Austria" in another language."""
    T = load(lang)
    say = lambda x: T.get(x, x)
    return T.get(label) or ", ".join(say(side) if side == WHOLE else f" {say('and')} ".join(say(p) for p in side.split(" and ")) for side in label.split(", "))


@cache
def load(lang):
    return json.loads((HERE / f"{lang}.json").read_text())


def have():
    return sorted(p.stem for p in HERE.glob("*.json"))


def name(lang):
    """What the language calls itself."""
    return load(lang)["language"]


def built(lang, js, brand):
    """docs/lang/<lang>.js"""
    T, (texts, looked) = load(lang), wanted(js)
    ids = {ident(x): T[x].replace("{{NAME}}", brand) for x in texts if x in T}
    assert len({ident(x) for x in texts}) == len(texts), "two texts share an id: make ident() longer"
    found = {x: T[x] for x in looked if x in T}
    for a in labels()[0]:
        found.setdefault(a, area(lang, a))
    return f"skiLang({json.dumps(lang)},{json.dumps(dict(cats=CATEGORIES[lang].split(), ids=ids, texts=found), ensure_ascii=False, separators=(',', ':'))})\n"


if __name__ == "__main__":
    js = (HERE.parent / "template.html").read_text()
    texts, looked = wanted(js)
    for lang in sys.argv[1:] or have():
        T = page_texts(lang)
        for x in page_wanted():
            if x not in T:
                print(f"{lang}, plain pages: no translation of {x!r}")
        for x in T.keys() - {*page_wanted(), "addresses"}:
            print(f"{lang}, plain pages: not used any more: {x!r}")
        T = load(lang)
        for x in texts + looked:
            if x not in T and x not in ("en/privacy/",):
                print(f"{lang}: no translation of {x!r}")
        for x in T.keys() - {*texts, *looked, "language"}:
            print(f"{lang}: not used any more: {x!r}")
