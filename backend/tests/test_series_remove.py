"""Serie entfernen: nur ohne Buecher im Bestand."""
import pytest
from fastapi import HTTPException

from abw import api, db


def _series(c, name, owned):
    sid = c.execute("INSERT INTO series(name, norm) VALUES(?,?)", (name, db.norm(name))).lastrowid
    eid = c.execute("INSERT INTO edition(series_id, lang, name, norm, audible_asin) VALUES(?,?,?,?,?)",
                    (sid, "en", name, db.norm(name), name)).lastrowid
    c.execute("INSERT INTO book(edition_id, lang, title, owned) VALUES(?,?,?,?)", (eid, "en", name, owned))
    return sid


def test_removes_series_without_owned_books():
    db.init()
    c = db.conn()
    sid = _series(c, "Remove Test", 0)
    assert api.remove_series(sid) == {"ok": True}
    assert not c.execute("SELECT 1 FROM series WHERE id=?", (sid,)).fetchone()
    assert not c.execute("SELECT 1 FROM edition WHERE series_id=?", (sid,)).fetchone()


def test_keeps_series_with_owned_books():
    db.init()
    c = db.conn()
    sid = _series(c, "Keep Test", 1)
    with pytest.raises(HTTPException) as err:
        api.remove_series(sid)
    assert err.value.status_code == 409
    assert c.execute("SELECT 1 FROM series WHERE id=?", (sid,)).fetchone()
