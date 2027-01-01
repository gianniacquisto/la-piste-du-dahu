"""The translations in app/lang, and the files the page loads them from."""
import json, re
import pytest
from skigraph import langs
from skigraph.export import APP, DOCS, NAME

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
