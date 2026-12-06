"""Mehrere Bibliotheken je Sprache (GitHub #10): Bestand aus allen, Ablage in die Bibliothek der Serie, Benutzer sehen
nur die Bibliotheken ihres Audiobookshelf-Kontos."""
import json
import os
from pathlib import Path

os.environ["ABW_NO_TASKS"] = "1"

import pytest
from fastapi.testclient import TestClient

from abw import abs as abs_mod
from abw import api, auth, config, db, libraries, library


def resp(data):
    return type("R", (), {"raise_for_status": lambda s: s, "json": lambda s: data})()


def item(iid, series, seq, author="A"):
    return {"id": iid, "relPath": f"{series}/{seq}", "media": {"numAudioFiles": 1, "duration": 3600, "size": 1,
            "metadata": {"title": f"{series} {seq}", "seriesName": f"{series} #{seq}", "authorName": author}}}


ITEMS = {"lib-main": [item("m1", "Cradle", "1"), item("m2", "Cradle", "2")],
         "lib-40k": [item("k1", "Horus Heresy", "1", "Dan Abnett"), item("k2", "Cradle", "3")],
         "lib-eltern": [item("p1", "Miss Marple", "1", "Agatha Christie")]}


class FakeAbs:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get(self, path, **kw):
        if path == "/api/me":
            return resp({"id": "abs-root", "mediaProgress": []})
        lib = path.split("/")[3]
        return resp({"results": ITEMS[lib] if kw["params"]["page"] == 0 else [], "total": len(ITEMS[lib])})


@pytest.fixture
def libs(monkeypatch):
    db.init()
    c = db.conn()
    for t in ("book", "edition", "edition_alias", "series", "user", "session", "watchlist", "follow"):
        c.execute(f"DELETE FROM {t}")
    monkeypatch.setattr(abs_mod, "_client", lambda: FakeAbs())
    config.save(c, {"ABS_LIBRARY_EN": "lib-main", "ABS_LIBRARY_DE": "", "LIBRARY_EN_ROOT": "/lib/main", "ABS_LIBRARIES_MORE": json.dumps(
        [{"id": "lib-40k", "lang": "en", "root": "/lib/40k"}, {"id": "lib-eltern", "lang": "en", "root": "/lib/eltern"}])})
    yield c
    config.save(c, {"ABS_LIBRARY_EN": None, "ABS_LIBRARY_DE": None, "LIBRARY_EN_ROOT": None, "ABS_LIBRARIES_MORE": None})
    for t in ("user", "session"):
        c.execute(f"DELETE FROM {t}")


def test_konfiguration():
    assert config.parse_libs('[{"id": "x", "lang": "it"}, {"id": "", "lang": "en"}, {"id": "y", "lang": "de"}]') == [{"id": "y", "lang": "de", "root": "", "trash": ""}]
    assert config.parse_libs("kaputt") == []
    assert config.libs_ok('[{"id": "x", "lang": "en", "root": "/a"}]') and not config.libs_ok('[{"id": "x", "lang": "en", "root": "a"}]')
    assert config.parse_libs('[{"id": "f", "lang": "fr", "root": "/lib/fr2"}]') == [{"id": "f", "lang": "fr", "root": "/lib/fr2", "trash": ""}]


def test_bestand_aus_allen_bibliotheken(libs):
    c = libs
    assert list(config.LIBS) == ["lib-main", "lib-40k", "lib-eltern"] and config.LANGS == ["en"]
    assert config.lib_root("lib-40k", "en") == Path("/lib/40k") and config.lib_root(None, "en") == Path("/lib/main")
    abs_mod.sync()
    lib = {r["abs_item_id"]: r["library"] for r in c.execute("SELECT abs_item_id, library FROM book")}
    assert lib == {"m1": "lib-main", "m2": "lib-main", "k1": "lib-40k", "k2": "lib-40k", "p1": "lib-eltern"}
    eds = {r["name"]: r["library"] for r in c.execute("SELECT name, library FROM edition")}
    assert eds == {"Cradle": "lib-main", "Horus Heresy": "lib-40k", "Miss Marple": "lib-eltern"}  # Mehrheit der Bücher
    # fehlender Band: Ordner der Bibliothek seiner Fassung; Pfad gibt die Bibliothek für den Scan
    eid = c.execute("SELECT id FROM edition WHERE name='Horus Heresy'").fetchone()[0]
    bid = c.execute("INSERT INTO book(edition_id, lang, title, owned) VALUES(?, 'en', 'Band 2', 0)", (eid,)).lastrowid
    assert libraries.root({"id": bid, "lang": "en"}) == Path("/lib/40k")
    assert libraries.lib_for_path("en", Path("/lib/40k/Horus Heresy/2")) == "lib-40k"
    assert libraries.lib_for_path("en", Path("/anderswo")) == "lib-main"


def test_benutzer_sieht_nur_seine_bibliotheken(libs):
    c = libs
    abs_mod.sync()
    with TestClient(api.app) as admin, TestClient(api.app) as eltern:
        admin.post("/api/auth/password", json={"user": "max", "password": "ein langes passwort"})
        admin.post("/api/users", json={"name": "eltern", "password": "noch ein passwort"})
        eltern.post("/api/auth/login", json={"user": "eltern", "password": "noch ein passwort"})
        uid = c.execute("SELECT id FROM user WHERE name='eltern'").fetchone()[0]
        names = lambda cl: sorted(s["name"] for s in cl.get("/api/series").json())
        assert names(eltern) == ["Cradle", "Horus Heresy", "Miss Marple"]  # ohne verknüpftes Konto: alles
        c.execute("UPDATE user SET abs_user_id='abs-eltern', abs_libs=? WHERE id=?",
                  (libraries.of_abs_user({"permissions": {"accessAllLibraries": False}, "librariesAccessible": ["lib-eltern"]}), uid))
        assert names(eltern) == ["Miss Marple"] and names(admin) == ["Cradle", "Horus Heresy", "Miss Marple"]
        cradle = c.execute("SELECT series_id FROM edition WHERE name='Cradle'").fetchone()[0]
        k1 = c.execute("SELECT id FROM book WHERE abs_item_id='k1'").fetchone()[0]
        assert eltern.get(f"/api/series/{cradle}").status_code == 404 and admin.get(f"/api/series/{cradle}").status_code == 200
        assert eltern.get(f"/api/player/book/{k1}").status_code == 404
        assert [a["name"] for a in eltern.get("/api/authors").json()] == ["Agatha Christie"]
        assert eltern.get("/api/stats").json()["totals"]["en"]["books"] == 1
        horus = c.execute("SELECT id FROM edition WHERE name='Horus Heresy'").fetchone()[0]
        assert eltern.post(f"/api/ratings/edition/{horus}", json={"stars": 5}).status_code == 404
        c.execute("INSERT INTO rating(user_id, book_id, stars, updated) VALUES(1, ?, 5, 'x')", (k1,))
        assert eltern.get("/api/ratings/stats?scope=all").json()["rated"] == 0
        assert admin.get("/api/ratings/stats?scope=all").json()["rated"] == 1
        # mit Zugriff auf 40k: Cradle erscheint mit dem einen Band aus dieser Bibliothek
        c.execute("UPDATE user SET abs_libs=? WHERE id=?", (json.dumps(["lib-eltern", "lib-40k"]), uid))
        s = eltern.get(f"/api/series/{cradle}").json()
        assert [b["sequence"] for e in s["editions"] for b in e["books"]] == ["3"]


def test_hinzugefuegtes_landet_in_der_bibliothek_des_benutzers(libs, monkeypatch):
    c = libs
    chef = auth.create("chef", "noch ein passwort", "admin")  # der erste Benutzer ist immer Administrator
    uid = auth.create("eltern", "noch ein passwort", "user")
    c.execute("UPDATE user SET abs_user_id='abs-eltern', abs_libs=? WHERE id=?", (json.dumps(["lib-eltern"]), uid))
    sid = c.execute("INSERT INTO series(name, norm) VALUES('Poirot', 'poirot')").lastrowid
    c.execute("INSERT INTO edition(series_id, lang, name, norm) VALUES(?, 'en', 'Poirot', 'poirot')", (sid,))
    library.place(c, uid, "en", sid, None)
    assert c.execute("SELECT library FROM edition WHERE series_id=?", (sid,)).fetchone()[0] == "lib-eltern"
    assert not libraries.hidden_editions(libraries.allowed({"id": uid, "role": "user"})) & {
        r[0] for r in c.execute("SELECT id FROM edition WHERE series_id=?", (sid,))}
    # Administrator: bleibt in der Hauptbibliothek
    sid2 = c.execute("INSERT INTO series(name, norm) VALUES('Dune', 'dune')").lastrowid
    c.execute("INSERT INTO edition(series_id, lang, name, norm) VALUES(?, 'en', 'Dune', 'dune')", (sid2,))
    library.place(c, chef, "en", sid2, None)
    assert c.execute("SELECT library FROM edition WHERE series_id=?", (sid2,)).fetchone()[0] is None


def test_rechte_aus_audiobookshelf():
    assert libraries.of_abs_user({"type": "user", "permissions": {"accessAllLibraries": True}}) is None
    assert libraries.of_abs_user({"type": "admin", "permissions": {"accessAllLibraries": False}}) is None
    assert libraries.of_abs_user({"type": "user", "permissions": {"accessAllLibraries": False}, "librariesAccessible": ["b", "a"]}) == '["a", "b"]'
