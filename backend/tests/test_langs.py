"""Sprachtabelle (langs.py): jede Sprache bekommt Einstellungen, Erkennung und Meldungen aus ihrem Eintrag."""
from abw import config, db, langs, scoring


def test_jede_sprache_hat_ihre_einstellungen():
    for x in langs.LANGS:
        up = x.code.upper()
        assert {f"ABS_LIBRARY_{up}", f"LIBRARY_{up}_ROOT", f"AUDIBLE_REGION_{up}"} <= set(config.FIELDS)
        assert config.FIELDS[f"AUDIBLE_REGION_{up}"].default == x.region and x.region in config.REGIONS
        assert config.AUDIBLE_LANG[x.code] == x.audible and config.LANG_NAME[x.code] == x.name
    assert config.CONTENT_LANGS[0] == "en"
    assert [c["code"] for c in config.content_view()] == list(config.CONTENT_LANGS)


def test_kennzeichen_im_releasenamen():
    def marked(lang, name):
        return scoring.marked(lang, name, set(scoring.words(name)))
    assert marked("de", "Autor - Titel (Ungekürzt) [German]")
    assert marked("de", "Titel-AUDiOBOOK-DE-2024") and not marked("de", "Casa de Papel")
    assert marked("fr", "Titel - Livre audio") and marked("fr", "Titel [FR] 2023") and not marked("fr", "Titel fr 2023")
    assert not marked("en", "Title Book 3 Unabridged")


def test_sprachzusatz_im_namen():
    assert db.norm("Syl (German Edition)") == db.norm("Syl") == db.norm("Syl (édition française)")
    assert langs.edition_mark("Syl (French Edition)") and langs.edition_mark("Syl (édition française)")
    assert not langs.edition_mark("Syl: German Shepherd")


def test_meldungen_aus_dem_eintrag():
    book = {"title": "Lunadea", "series": "Syl", "author": "Autor", "lang": "fr", "sequence": "3", "runtime_min": 600}
    why = [r["text"] for r in scoring.score(book, {"title": "Syl 3 Lunadea German Hoerbuch", "size": 0})["reasons"]]
    assert "Deutsche Ausgabe, gesucht ist Französisch" in why
    why = [r["text"] for r in scoring.score(book, {"title": "Syl 3 Lunadea VF", "size": 0})["reasons"]]
    assert "Als französisch gekennzeichnet" in why


def test_niederlaendisch():
    """Niederländisch nur als Eintrag in langs.py: Einstellungen, Kennzeichen, Meldungen und Übersetzung."""
    from abw import i18n
    assert "nl" in config.CONTENT_LANGS and config.FIELDS["AUDIBLE_REGION_NL"].default == "de"
    assert scoring.marked("nl", "Bitter - Luisterboek", {"bitter", "luisterboek"}) and scoring.marked("nl", "Fallon (NL)", {"fallon", "nl"})
    assert db.norm("Toy Story (Dutch Edition)") == db.norm("Toy Story")
    book = {"title": "Bitter (Dutch Edition)", "series": "", "author": "Ann Galland", "lang": "nl", "sequence": None, "runtime_min": 500}
    why = lambda t: [r["text"] for r in scoring.score(book, {"title": t, "size": 0})["reasons"]]
    assert "Als niederländisch gekennzeichnet" in why("Ann Galland - Bitter - Luisterboek NL")
    assert "Deutsche Ausgabe, gesucht ist Niederländisch" in why("Ann Galland - Bitter (Ungekürzt)")
    en = dict(book, title="Bitter", lang="en")
    assert "Niederländische Ausgabe, gesucht ist Englisch" in [r["text"] for r in scoring.score(en, {"title": "Ann Galland - Bitter Nederlands", "size": 0})["reasons"]]
    assert i18n.tr("Niederländische Ausgabe, gesucht ist Englisch", "en") == "Dutch edition, English wanted"
    assert i18n.tr("Als niederländisch gekennzeichnet", "en") == "Marked as Dutch"
