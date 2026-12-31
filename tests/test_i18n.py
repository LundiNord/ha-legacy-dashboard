"""The app's own words: a language has to be complete and keep its placeholders."""
import re

import i18n

PLACEHOLDER = re.compile(r"%[sdg]")


def test_pt_has_every_key():
    assert [k for k in i18n.EN if k not in i18n.PT] == []


def test_pt_has_no_unknown_key():
    assert [k for k in i18n.PT if k not in i18n.EN] == []


def test_same_placeholders():
    for key, text in i18n.PT.items():
        if not isinstance(text, str):
            continue  # the short date lists
        assert PLACEHOLDER.findall(text) == PLACEHOLDER.findall(i18n.EN[key]), key


def test_normalize():
    assert i18n.normalize("pt") == "pt"
    assert i18n.normalize("pt-BR") == "pt"
    assert i18n.normalize("PT_pt") == "pt"
    assert i18n.normalize("de") == "en"  # German has no table yet: English words
    assert i18n.normalize("") == "en"
    assert i18n.normalize(None) == "en"


def test_falls_back_to_english():
    assert i18n.t("de", "back") == "Back"
    assert i18n.t("pt", "back") == "Voltar"
    assert i18n.t("pt", "no_such_key") == "no_such_key"


def test_placeholders_are_filled():
    assert i18n.t("en", "dashboard_error", "x", "y") == "Dashboard **x** couldn't be loaded: y"
    assert i18n.t("pt", "clear_done", 3) == "Limpar 3 concluídos"


def test_short_dates():
    assert i18n.short_days("pt")[0] == "Seg"
    assert i18n.short_days("de")[0] == "Mon"
    assert i18n.short_months("pt")[0] == "jan"


def test_for_js():
    words = i18n.for_js("pt")
    assert words["now"] == "agora"
    assert words["daysShort"][0] == "Dom"  # app.js starts the week on Sunday
    assert len(words["daysShort"]) == 7
    assert len(words["monthsShort"]) == 12
    assert "demoNote" in words
