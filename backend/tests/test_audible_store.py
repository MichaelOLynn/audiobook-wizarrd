"""Audible-Store je Bibliothek (GitHub #5): Abfragen, Match in Audiobookshelf, Links und Neuabgleich beim Wechsel."""
import pytest
from fastapi.testclient import TestClient

from abw import audible, config, db
from abw.api import app


@pytest.fixture
def client(monkeypatch):
    db.init()
    monkeypatch.delenv("AUDIBLE_REGION_EN", raising=False)
    monkeypatch.delenv("AUDIBLE_REGION_DE", raising=False)
    monkeypatch.delenv("AUDIBLE_REGION_FR", raising=False)
    monkeypatch.delenv("AUDIBLE_REGION_NL", raising=False)
    config.reload(db.conn())
    monkeypatch.setattr("abw.tasks.request", lambda key: None)
    yield TestClient(app)
    db.conn().execute("DELETE FROM setting WHERE key LIKE 'cfg:%'")
    monkeypatch.undo()
    config.reload()


def test_grundwerte_wie_bisher(client):
    assert config.MARKETPLACE == {"en": "https://api.audible.com", "de": "https://api.audible.de", "fr": "https://api.audible.fr", "nl": "https://api.audible.de"}
    assert config.ABS_PROVIDER == {"en": "audible", "de": "audible.de", "fr": "audible.fr", "nl": "audible.de"}
    assert client.get("/api/auth/state").json()["audible_sites"] == {"en": "audible.com", "de": "audible.de", "fr": "audible.fr", "nl": "audible.de"}


def test_leere_variable_gilt_als_grundwert(monkeypatch):
    monkeypatch.setenv("AUDIBLE_REGION_DE", "")
    config.reload()
    assert config.raw("AUDIBLE_REGION_DE") == "de" and config.MARKETPLACE["de"] == "https://api.audible.de"
    monkeypatch.undo()
    config.reload()


def test_store_waehlen_und_neu_zuordnen(client):
    c = db.conn()
    sid = c.execute("INSERT INTO series(name, norm) VALUES('Discworld','discworld')").lastrowid
    owned = c.execute("INSERT INTO edition(series_id, lang, name, norm, audible_asin, kind, synced_at) VALUES(?,?,?,?,?,?,?)",
                      (sid, "en", "Discworld", "discworld", "B0SERIESUS", None, "2026-12-01")).lastrowid
    c.execute("INSERT INTO book(edition_id, lang, asin, title, owned) VALUES(?,?,?,?,1)", (owned, "en", "B0BOOKUK01", "Guards! Guards!"))
    sid2 = c.execute("INSERT INTO series(name, norm) VALUES('Culture','culture')").lastrowid
    added = c.execute("INSERT INTO edition(series_id, lang, name, norm, audible_asin, synced_at) VALUES(?,?,?,?,?,?)",
                      (sid2, "en", "Culture", "culture", "B0SERIES02", "2026-12-01")).lastrowid
    de = c.execute("INSERT INTO edition(series_id, lang, name, norm, audible_asin, synced_at) VALUES(?,?,?,?,?,?)",
                   (sid, "de", "Scheibenwelt", "scheibenwelt", "B0SERIESDE", "2026-12-01")).lastrowid
    assert client.put("/api/config", json={"values": {"AUDIBLE_REGION_EN": "mars"}}).status_code == 400
    assert client.put("/api/config", json={"values": {"AUDIBLE_REGION_EN": "uk"}}).status_code == 200
    assert config.MARKETPLACE["en"] == "https://api.audible.co.uk" and config.ABS_PROVIDER["en"] == "audible.uk"
    assert config.AUDIBLE_SITE == {"en": "audible.co.uk", "de": "audible.de", "fr": "audible.fr", "nl": "audible.de"}
    rows = {r["id"]: r for r in c.execute("SELECT id, audible_asin, synced_at FROM edition")}
    assert rows[owned]["audible_asin"] is None and rows[owned]["synced_at"] is None  # über den Bestand neu zuordnen
    assert rows[added]["audible_asin"] == "B0SERIES02" and rows[added]["synced_at"] is None  # ohne Bestand: Serie bleibt
    assert rows[de]["audible_asin"] == "B0SERIESDE" and rows[de]["synced_at"] == "2026-12-01"  # andere Sprache unberührt


def test_serie_im_store_unbekannt_verwirft_keine_baende(client, monkeypatch):
    c = db.conn()
    sid = c.execute("INSERT INTO series(name, norm) VALUES('Culture X','culturex')").lastrowid
    eid = c.execute("INSERT INTO edition(series_id, lang, name, norm, audible_asin) VALUES(?,?,?,?,?)",
                    (sid, "en", "Culture X", "culturex", "B0SERIES03")).lastrowid
    c.execute("INSERT INTO book(edition_id, lang, asin, title, owned) VALUES(?,?,?,?,0)", (eid, "en", "B0MISSING1", "Excession"))
    monkeypatch.setattr(audible, "series_children", lambda lang, asin: (None, []))
    assert audible.sync_edition(eid).startswith("Fehler")
    assert c.execute("SELECT COUNT(*) FROM book WHERE edition_id=?", (eid,)).fetchone()[0] == 1
    assert c.execute("SELECT sync_error FROM edition WHERE id=?", (eid,)).fetchone()[0] == audible.NO_SERIES["store"]
