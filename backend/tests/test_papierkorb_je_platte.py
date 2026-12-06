"""Papierkorb auf der Platte der Bibliothek (#15) und Downloads, deren Buch gelöscht wurde (#16)."""
import shutil

import pytest

from abw import config, convert, db, importer, libraries, search, verify
from test_convert import make_book


def other_disk(monkeypatch, lib):
    """Bibliothek lib liegt auf einer anderen Platte als LIBRARY_TRASH."""
    monkeypatch.setattr(libraries, "same_fs", lambda src, dst: not str(src).startswith(str(lib)))


def test_trash_stays_on_the_disk_of_the_library(tmp_path, monkeypatch):
    lib, trash = tmp_path / "lib", tmp_path / "trash"
    lib.mkdir()
    monkeypatch.setattr(config, "LIBRARY_TRASH", trash)
    assert libraries.trash(lib) == trash  # gleiche Platte
    other_disk(monkeypatch, lib)
    assert libraries.trash(lib) == lib / ".abw-trash"
    monkeypatch.setattr(config, "LIBS", {"x": {"id": "x", "lang": "en", "root": lib, "main": False}})
    assert libraries.trash_roots() == [trash]  # eigener Papierkorb zählt erst, wenn er angelegt ist
    (lib / ".abw-trash").mkdir()
    assert libraries.trash_roots() == [trash, lib / ".abw-trash"]


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg fehlt")
def test_conversion_in_library_on_other_disk_moves_originals_there(tmp_path, monkeypatch):
    book, folder, trash = make_book(tmp_path, monkeypatch)
    lib = tmp_path / "lib"
    other_disk(monkeypatch, lib)
    monkeypatch.setattr(config, "LIBS", {})
    # liegt im Papierkorb heute schon ein Ordner des Buchs, meldet das schon die Planung, nicht erst das Ende der Umwandlung
    convert.trash_dir(book).mkdir(parents=True)
    assert "Im Papierkorb liegt heute schon ein Ordner dieses Buches" in convert.plan(book)["problems"]
    convert.trash_dir(book).rmdir()
    assert not convert.plan(book)["problems"]
    convert.convert(book)
    assert len(list((lib / ".abw-trash").rglob("*.mp3"))) == 3 and not trash.exists()

def add_download(c, book_id, marker, state="arrived", parent_id=None):
    return c.execute("INSERT INTO download(book_id, source, release_title, guid, marker, state, parent_id, created, updated)"
                     " VALUES(?,?,?,?,?,?,?,?,?)", (book_id, "usenet", "R", marker, marker, state, parent_id, "2026", "2026")).lastrowid


def test_deleting_a_book_fails_its_open_downloads():
    db.init()
    c = db.conn()
    bid = c.execute("INSERT INTO book(lang, title, author, owned) VALUES('en','Gone Book','A',0)").lastrowid
    open_, done = add_download(c, bid, "abw-t-gone1"), add_download(c, bid, "abw-t-gone2", "imported")
    c.execute("DELETE FROM book WHERE id=?", (bid,))
    rows = {r["id"]: r for r in c.execute("SELECT id, state, error FROM download WHERE id IN (?,?)", (open_, done))}
    assert rows[open_]["state"] == "failed" and rows[open_]["error"] == search.BOOK_GONE
    assert rows[done]["state"] == "imported"


def test_arrival_check_skips_download_without_book(tmp_path, monkeypatch):
    db.init()
    c = db.conn()
    c.execute("UPDATE download SET state='failed' WHERE state='arrived'")
    bid = c.execute("INSERT INTO book(lang, title, author, owned) VALUES('en','Still Here','A',0)").lastrowid
    gone = c.execute("SELECT COALESCE(MAX(id), 0) + 1000 FROM book").fetchone()[0]
    orphan = add_download(c, gone, "abw-t-orphan", parent_id=1)  # aus einer Zeit vor dem Trigger
    ok = add_download(c, bid, "abw-t-ok", parent_id=1)
    monkeypatch.setattr(importer, "source_root", lambda source: tmp_path)
    monkeypatch.setattr(verify, "verify", lambda book, folder, speech=True, release="", siblings=(): {"verdict": "passed", "checks": [], "files": 1, "minutes": 0})
    monkeypatch.setattr(db, "setting", lambda key: None)
    search.verify_arrived()
    state = {r["id"]: (r["state"], r["error"]) for r in c.execute("SELECT id, state, error FROM download WHERE id IN (?,?)", (orphan, ok))}
    assert state[orphan] == ("failed", search.BOOK_GONE) and state[ok][0] == "verified"
