"""Einzelne Bände ignorieren (z. B. Zwischenband 7.5): zählen nicht als fehlend, werden nicht gesucht, bleiben beim Abgleich."""
from datetime import date

from fastapi.testclient import TestClient

from abw import api, audible, db, search


def child(asin, seq, day="2024-01-01"):
    return {"asin": asin, "sequence": seq, "title": f"Band {seq}", "subtitle": None, "author": "Autorin A", "narrator": "N",
            "release_date": day, "runtime_min": 500, "cover_url": None, "language": "english", "content_type": "Product", "format_type": "unabridged"}


def setup():
    db.init()
    c = db.conn()
    for t in ("book", "edition", "series", "download", "book_search"):
        c.execute(f"DELETE FROM {t}")
    sid = c.execute("INSERT INTO series(name, norm) VALUES('Zyklus I','zyklusi')").lastrowid
    eid = c.execute("INSERT INTO edition(series_id, lang, name, norm, audible_asin, monitored) VALUES(?,?,?,?,?,1)",
                    (sid, "en", "Zyklus I", "zyklusi", "SER")).lastrowid
    c.execute("INSERT INTO book(edition_id, lang, asin, title, sequence, seq, owned, abs_item_id, author) VALUES(?,?,?,?,?,?,1,'x','Autorin A')",
              (eid, "en", "A1", "Band 1", "1", 1.0))
    spin = c.execute("INSERT INTO book(edition_id, lang, asin, title, sequence, seq, release_date, owned, author) VALUES(?,?,?,?,?,?,?,0,'Autorin A')",
                     (eid, "en", "A15", "Band 1.5", "1.5", 1.5, "2024-01-01")).lastrowid
    return c, sid, eid, spin


def candidates(c):
    return {r["id"] for r in c.execute(search.CANDIDATES, {"today": date.today().isoformat()})}


def test_ignorierter_band_fehlt_nicht_und_wird_nicht_gesucht():
    c, sid, eid, spin = setup()
    client = TestClient(api.app)
    assert api.load()[sid]["missing"] == 1 and spin in candidates(c)
    assert client.post(f"/api/books/{spin}/ignore", json={"ignored": True}).status_code == 200
    s = api.load()[sid]
    e = s["editions"][0]
    assert s["missing"] == 0 and e["total"] == 1 and "complete" in s["flags"]
    assert e["_states"] == ["owned", "ignored"]
    assert spin not in candidates(c)
    client.post(f"/api/books/{spin}/ignore", json={"ignored": False})
    assert api.load()[sid]["missing"] == 1 and spin in candidates(c)


def test_band_im_bestand_laesst_sich_nicht_ignorieren():
    c, sid, eid, spin = setup()
    owned = c.execute("SELECT id FROM book WHERE owned=1").fetchone()[0]
    assert TestClient(api.app).post(f"/api/books/{owned}/ignore", json={"ignored": True}).status_code == 404


def test_markierung_bleibt_beim_audible_abgleich():
    c, sid, eid, spin = setup()
    c.execute("UPDATE book SET ignored='2026-12-08' WHERE id=?", (spin,))
    ed = c.execute("SELECT * FROM edition WHERE id=?", (eid,)).fetchone()
    audible._merge(c, ed, "SER", [child("A1", "1"), child("A15", "1.5")])
    assert c.execute("SELECT ignored FROM book WHERE id=?", (spin,)).fetchone()[0] == "2026-12-08"
