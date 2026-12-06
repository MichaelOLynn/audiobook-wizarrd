"""Ordnerstruktur prüfen: Vorschläge alt → neu, Umzug per rename mit Meldung an Audiobookshelf, Rücknahme."""
import os

os.environ["ABW_NO_TASKS"] = "1"

import pytest

from abw import abs as abs_mod
from abw import config, db, restructure


class FakeAbs:
    """Audiobookshelf mit einem Element je Buch; der Ordner-Wächter übernimmt den gemeldeten Pfad."""
    def __init__(self):
        self.items, self.patched, self.follow = {}, [], True

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get(self, url, **kw):
        item = self.items[url.rsplit("/", 1)[1]]
        return type("R", (), {"raise_for_status": lambda s: s, "json": lambda s: item})()

    def patch(self, url, json=None):
        self.patched.append((url, json))
        self.items[url.split("/")[3]]["media"]["metadata"].update(json["metadata"])
        return type("R", (), {"raise_for_status": lambda s: s})()


@pytest.fixture
def lib(tmp_path, monkeypatch):
    db.init()
    c = db.conn()  # die Test-Datenbank ist geteilt: Downloads und Bücher anderer Tests sollen nicht mitzählen
    c.execute("DELETE FROM download")
    c.execute("UPDATE book SET owned=0")
    root = tmp_path / "lib"
    root.mkdir()
    monkeypatch.setattr(config, "LIBRARY_ROOT", {"en": root, "de": root})
    monkeypatch.setattr(config, "LIBS", {})
    monkeypatch.setattr(config, "FOLDER_SERIES", "{series}/<Book {seq} - >{title}")
    monkeypatch.setattr(config, "FOLDER_SINGLE", "Standalone - {author}/{title}")
    fake = FakeAbs()
    monkeypatch.setattr(abs_mod, "_client", lambda: fake)

    def scan(lang, path):
        rel = os.path.relpath(path, root)
        for item in fake.items.values():
            if fake.follow and item["_dir"] == item["_old"]:
                item["relPath"], item["_dir"] = rel, rel
                item["media"]["metadata"]["series"] = [{"name": rel.split("/")[0], "sequence": None}]  # liest den Ordner
    monkeypatch.setattr(abs_mod, "scan", scan)
    monkeypatch.setattr(restructure.time, "sleep", lambda s: None)
    monkeypatch.setattr(restructure, "WAIT", 0)
    return root, fake


def add_book(root, fake, title, rel, series=None, seq=None, author="Ann Author", files=("a.m4b",)):
    c = db.conn()
    eid = None
    if series:
        sid = c.execute("INSERT INTO series(name, norm) VALUES(?,?)", (series, f"{series}-{os.urandom(4).hex()}")).lastrowid
        eid = c.execute("INSERT INTO edition(series_id, lang, name, norm) VALUES(?,?,?,?)", (sid, "en", series, f"{series}{sid}")).lastrowid
    item = f"li_{os.urandom(6).hex()}"
    bid = c.execute("INSERT INTO book(edition_id, lang, title, author, sequence, seq, owned, rel_path, abs_item_id) VALUES(?,?,?,?,?,?,1,?,?)",
                    (eid, "en", title, author, seq, float(seq) if seq else None, rel, item)).lastrowid
    (root / rel).mkdir(parents=True)
    for f in files:
        (root / rel / f).write_bytes(b"x")
    fake.items[item] = {"relPath": rel, "_dir": rel, "media": {"metadata": {"title": title, "subtitle": None,
                        "series": [{"name": series or "", "sequence": seq}] if series else []}}}

    def follow_old():
        fake.items[item]["_old"] = fake.items[item]["_dir"]
    follow_old()
    return bid, item, follow_old


def prop(bid):
    o = restructure.overview(limit=100000)
    return next((p for p in o["ready"] + o["blocked"] if p["book_id"] == bid), None)


def test_vorschlag_und_gleichwertige_namen(lib):
    root, fake = lib
    ok, _, _ = add_book(root, fake, "Die drei ??? und der Super-Papagei", "Die drei ???/Book 1 - Die drei ??? und der Super-Papagei",
                        series="Die drei ???", seq="1")
    off, _, _ = add_book(root, fake, "Wyrd Sisters", "Pratchett misc/Wyrd Sisters", series="Discworld Witches", seq="2")
    single, _, _ = add_book(root, fake, "Solo Book", "Solo Book")
    assert prop(ok) is None  # «???» fällt im Schema weg, gilt aber als gleich
    p = prop(off)
    assert p["to"] == "Discworld Witches/Book 2 - Wyrd Sisters" and p["kind"] == "group" and not p["problems"]
    assert prop(single)["to"] == "Standalone - Ann Author/Solo Book"


def test_verschieben_behaelt_element_und_serie_und_laesst_sich_zuruecknehmen(lib):
    root, fake = lib
    bid, item, follow_old = add_book(root, fake, "The Hobbit", "Tolkien/Book? - The Hobbit", series="Middle-earth", seq="1")
    (root / "Tolkien/Book? - The Hobbit/a.m4b").unlink()
    seed = root.parent / "seed.m4b"  # Datei des seedenden Torrents
    seed.write_bytes(b"x")
    os.link(seed, root / "Tolkien/Book? - The Hobbit/a.m4b")
    r = restructure.move(bid)
    assert r["abs_ok"]
    new = root / "Middle-earth/Book 1 - The Hobbit"
    assert (new / "a.m4b").stat().st_nlink > 1  # Hardlink bleibt Hardlink
    assert not (root / "Tolkien").exists()  # leer gewordener Ordner entfernt
    assert db.conn().execute("SELECT rel_path FROM book WHERE id=?", (bid,)).fetchone()[0] == "Middle-earth/Book 1 - The Hobbit"
    assert fake.items[item]["media"]["metadata"]["series"] == [{"name": "Middle-earth", "sequence": "1"}]  # Serie zurückgeschrieben
    assert prop(bid) is None
    mid = db.conn().execute("SELECT id FROM folder_move WHERE book_id=?", (bid,)).fetchone()[0]
    follow_old()
    restructure.undo(mid)
    assert (root / "Tolkien/Book? - The Hobbit/a.m4b").exists() and not new.exists()
    with pytest.raises(LookupError):
        restructure.undo(mid)


def test_hindernisse(lib):
    root, fake = lib
    a, _, _ = add_book(root, fake, "Dune", "Dune Sequence/Book 1 - Dune", series="Dune Saga", seq="1")
    b, _, _ = add_book(root, fake, "Dune", "Dune Sequence/Book 12 - Dune", series="Dune Saga", seq="1")
    assert "Ein anderes Buch bekäme denselben Ordner" in prop(a)["problems"]
    with pytest.raises(ValueError):
        restructure.move(b)
    c, _, _ = add_book(root, fake, "Outer", "Wrong Place/Outer", series="Outer Saga", seq="1")
    add_book(root, fake, "Inner", "Wrong Place/Outer/Inner", series="Outer Saga", seq="2")
    assert "Im Ordner liegen weitere Bücher" in prop(c)["problems"]
    d, _, _ = add_book(root, fake, "Taken", "Somewhere/Taken", series="Taken Saga", seq="1")
    (root / "Taken Saga/Book 1 - Taken").mkdir(parents=True)
    with pytest.raises(ValueError, match="überschreibt nichts"):
        restructure.move(d)
    assert (root / "Somewhere/Taken/a.m4b").exists()


def test_audiobookshelf_uebernimmt_nicht(lib):
    root, fake = lib
    bid, _, _ = add_book(root, fake, "Slow", "Elsewhere/Slow", series="Slow Saga", seq="3")
    fake.follow = False
    r = restructure.move(bid)
    assert not r["abs_ok"] and "noch nicht" in r["text"]
    assert (root / "Slow Saga/Book 3 - Slow/a.m4b").exists()


def test_sammelumzug_laeuft_im_hintergrund(lib):
    root, fake = lib
    a, _, _ = add_book(root, fake, "First", "Misc/First", series="Batch Saga", seq="1")
    b, _, _ = add_book(root, fake, "Second", "Misc/Second", series="Batch Saga", seq="2")
    r = restructure.move_many([a, b, a])
    assert r["job"]["total"] == 2
    restructure._thread.join(5)
    job = restructure.overview()["job"]
    assert not job["running"] and job["done"] == 2 and job["text"] == "2 verschoben"
    assert (root / "Batch Saga/Book 2 - Second/a.m4b").exists()
    restructure._job["running"] = True  # zweiter Start während eines Laufs
    try:
        with pytest.raises(ValueError):
            restructure.move_many([a])
    finally:
        restructure._job["running"] = False
