"""The translations in app/lang, and the files the page loads them from."""
import json, re
import pytest
from skigraph import langs
from skigraph.export import APP, DOCS, NAME
from skigraph.pages import WORDS, slug
from skigraph.parts import PARTS
from skigraph.resorts import RESORTS

SRC = (APP / "template.html").read_text()
TEXTS, LOOKED = langs.wanted(SRC)
VALUE = re.compile(r"\{(\d)([|?])?((?:[^{}])*)\}")


def test_every_call_is_read():
    """A call whose English half is not one string has to come from a table that langs.py knows."""
    assert len(TEXTS) > 500 and "Settings" in TEXTS and "Steepest {0}" in TEXTS
    assert len({langs.ident(x) for x in TEXTS}) == len(TEXTS)
    assert langs.text("`${n===1?'a':'b'} of ${km(x)}`") == ("{0|a|b} of {1}", ["n", "km(x)"])


@pytest.mark.parametrize("lang", langs.have())
def test_translations(lang):
    T, forms = langs.load(lang), len(langs.CATEGORIES[lang].split())
    assert T["language"]
    assert len(lang) == 2 and lang not in ("en", "fr")
    unused = T.keys() - {*TEXTS, *LOOKED, "language"}
    assert not unused, "remove these"
    for en, t in T.items():
        assert t.strip() or not en.strip(), en
        assert {m[1] for m in VALUE.finditer(t)} == {m[1] for m in VALUE.finditer(en)}, (en, t)
        assert not re.search(r"[{}]", VALUE.sub("", t).replace("{{NAME}}", "")), (en, t)
        for m in VALUE.finditer(t):
            if m[2] == "|":
                assert len(m[3].split("|")) == forms, (en, t)
            elif m[2] == "?":
                assert m[3].count("|") == 1, (en, t)
        assert ("<" in en) == ("<" in t), (en, t)


@pytest.mark.parametrize("lang", langs.have())
def test_built(lang):
    """docs/lang/ is up to date with app/lang/ and the template."""
    assert (DOCS / "lang" / f"{lang}.js").read_text() == langs.built(lang, SRC, NAME)


FIELD = re.compile(r"\{(\w+)(\|[^{}]*)?\}")
PLAIN = langs.page_wanted()


@pytest.mark.parametrize("lang", langs.have())
def test_plain_pages(lang):
    """Every text of the pages for search engines is there, with the values of the English one."""
    T, forms = langs.page_texts(lang), len(langs.CATEGORIES[lang].split())
    assert len(PLAIN) > 150 and T.keys() == {*PLAIN, "addresses"}
    for en in PLAIN:
        assert T[en].strip(), en
        assert {m[1] for m in FIELD.finditer(T[en])} == {m[1] for m in FIELD.finditer(en)}, (en, T[en])
        assert not re.search(r"[{}<>]", FIELD.sub("", T[en])), (en, T[en])
        assert all(m[2].count("|") == forms for m in FIELD.finditer(T[en]) if m[2]), (en, T[en])


def test_plain_page_addresses():
    """Parts of addresses are plain letters, and no two pages of a language share one."""
    areas = {slug(c["name"]) for c in RESORTS.values()} | {slug(n) for towns in PARTS.values() for n in towns}
    for lang, words in WORDS.items():
        assert len({*words}) == len(words) == len(WORDS["en"]) and not areas & {*words}, lang
        assert all(re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", w) for w in words), lang


@pytest.mark.parametrize("lang, n, form", [("pl", 22, "few"), ("pl", 12, "many"), ("cs", 22, "other"), ("sl", 102, "two"), ("sl", 5, "other"), ("hr", 21, "one"), ("ro", 20, "other"), ("ro", 119, "few"), ("lt", 11, "other"), ("lt", 21, "one"), ("lv", 30, "zero"), ("lv", 11, "zero"), ("lv", 22, "other"), ("de", 1, "one"), ("de", 0, "other")])
def test_plural(lang, n, form):
    assert langs.CATEGORIES[lang].split()[langs.plural(lang, n)] == form
