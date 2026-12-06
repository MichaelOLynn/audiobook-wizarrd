"""Gespeicherte Suche: zweiter Aufruf fragt die Quellen nicht neu, gesperrte Treffer werden trotzdem markiert."""
from abw import db, search, usenet, torrent


def test_stored_results_are_returned_without_searching_again(monkeypatch):
    db.init()
    c = db.conn()
    bid = c.execute("INSERT INTO book(lang, title, author, owned) VALUES('en','Half a King','Joe Abercrombie',0)").lastrowid
    calls = []
    rel = {"guid": "g1", "source": "usenet", "title": "Joe Abercrombie - Half a King", "indexer": "X", "size": 300_000_000}
    monkeypatch.setattr(usenet, "configured", lambda: True)
    monkeypatch.setattr(usenet, "search", lambda book, enough=None: (calls.append(1) or [dict(rel)], []))
    monkeypatch.setattr(torrent, "configured", lambda: False)

    first = search.guided(bid)
    again = search.guided(bid, fresh=False)
    assert len(calls) == 1 and again["cached"] and not first["cached"]
    assert again["results"][0]["guid"] == "g1" and again["results"][0]["verdict"] == first["results"][0]["verdict"] != "verworfen"

    c.execute("INSERT INTO download(book_id, source, release_title, guid, marker, state, created, updated) VALUES(?,?,?,?,?,?,?,?)",
              (bid, "usenet", "R", "g1", "abw-test-cache", "failed", "2026", "2026"))
    assert search.guided(bid, fresh=False)["results"][0]["verdict"] == "verworfen"
    assert search.guided(bid, fresh=True) and len(calls) == 2


def test_dismiss_declines_unsure_hits_until_a_new_one_appears(monkeypatch):
    db.init()
    c = db.conn()
    bid = c.execute("INSERT INTO book(lang, title, author, owned) VALUES('en','Half a King','Joe Abercrombie',0)").lastrowid
    hits = [{"guid": "u1", "source": "usenet", "title": "Joe Abercrombie - Half a King", "indexer": "X", "size": 300_000_000}]
    monkeypatch.setattr(usenet, "configured", lambda: True)
    monkeypatch.setattr(usenet, "search", lambda book, enough=None: ([dict(h) for h in hits], []))
    monkeypatch.setattr(torrent, "configured", lambda: False)
    assert search.guided(bid)["results"][0]["verdict"] == "unsicher"
    before = search.guided(bid)["results"][0]["score"]
    c.execute("INSERT INTO book_search(book_id, attempts, last_search, last_result, hits, unsure) VALUES(?,1,'2026','unsure',1,1)", (bid,))
    assert search.dismiss(bid) == 1
    # Abgelehnt heisst seit 13.11.: 5 Punkte Abzug, kein hartes Aus (gespeichert und nach neuer Suche)
    for res in (search.guided(bid, fresh=False), search.guided(bid)):
        r = res["results"][0]
        assert r["score"] == before - 5 and r["declined"] and r["reasons"][0]["points"] == -5
        assert not res["listed"]  # bringt den Band nicht zurück unter «Treffer wählen»
    assert search.open_unsure(search.guided(bid)["results"]) == 0
    hits.append({"guid": "u2", "source": "usenet", "title": "Half a King - Joe Abercrombie", "indexer": "X", "size": 300_000_000})
    res = search.guided(bid)["results"]
    assert {r["guid"]: bool(r.get("declined")) for r in res} == {"u1": True, "u2": False} and search.open_unsure(res) == 1


def test_declined_hit_is_never_sure_and_drops_below_threshold():
    db.init()
    c = db.conn()
    bid = c.execute("INSERT INTO book(lang, title, author, owned) VALUES('en','X','Y',0)").lastrowid
    c.execute("INSERT INTO book_reject(book_id, guid, at) VALUES(?,?,?)", (bid, "a", "2026"))
    c.execute("INSERT INTO book_reject(book_id, guid, at) VALUES(?,?,?)", (bid, "b", "2026"))
    rs = [{"guid": "a", "verdict": "sicher", "score": 90, "reasons": []}, {"guid": "b", "verdict": "unsicher", "score": 42, "reasons": []}]
    search._mark_blocked(bid, rs)
    assert [(r["verdict"], r["score"]) for r in rs] == [("unsicher", 85), ("verworfen", 37)]


def test_listed_band_without_unsure_hits_can_still_be_dismissed(monkeypatch):
    """Band steht unter «Treffer wählen», die gespeicherte Suche zeigt aber keinen unsicheren Treffer mehr (Sword Art Online 15)."""
    db.init()
    c = db.conn()
    bid = c.execute("INSERT INTO book(lang, title, author, owned) VALUES('en','Sword Art Online 15','Reki Kawahara',0)").lastrowid
    hits = [{"guid": "e1", "source": "usenet", "title": "Sword Art Online 15 Reki Kawahara EPUB", "indexer": "X", "size": 2_000_000}]
    monkeypatch.setattr(usenet, "configured", lambda: True)
    monkeypatch.setattr(usenet, "search", lambda book, enough=None: ([dict(h) for h in hits], []))
    monkeypatch.setattr(torrent, "configured", lambda: False)
    listed = lambda: c.execute("SELECT last_result FROM book_search WHERE book_id=?", (bid,)).fetchone()["last_result"] == "unsure"
    mark = lambda: c.execute("INSERT OR REPLACE INTO book_search(book_id, attempts, last_search, next_search, last_result, hits, unsure)"
                             " VALUES(?,1,'2026','2026','unsure',1,1)", (bid,))
    mark()
    c.execute("INSERT INTO book_result(book_id, searched_at, payload) VALUES(?,?,?)",
              (bid, "2026", '{"results": [{"guid": "e1", "title": "Sword Art Online 15 Reki Kawahara EPUB", "verdict": "verworfen", "score": 0, "reasons": []}]}'))
    stored = search.guided(bid, fresh=False)
    assert stored["listed"] and not any(r["verdict"] == "unsicher" for r in stored["results"])
    assert search.dismiss(bid) == 0 and not listed()
    # Eine frische Suche ohne unsicheren Treffer nimmt den Band von selbst aus der Liste
    mark()
    out = search.guided(bid)
    assert all(r["verdict"] == "verworfen" for r in out["results"]) and not out["listed"] and not listed()


def test_search_carries_current_book_details(monkeypatch):
    """Kopf der Trefferauswahl: Sprecher, Sprache und Erscheinungsdatum kommen auch bei gespeicherter Suche frisch mit."""
    db.init()
    c = db.conn()
    bid = c.execute("INSERT INTO book(lang, title, author, narrator, sequence, release_date, owned)"
                    " VALUES('en','Half a King','Joe Abercrombie','Ben Elliot','1','2014-07-08',0)").lastrowid
    monkeypatch.setattr(usenet, "configured", lambda: True)
    monkeypatch.setattr(usenet, "search", lambda book, enough=None: ([], []))
    monkeypatch.setattr(torrent, "configured", lambda: False)
    search.guided(bid)
    c.execute("UPDATE book SET narrator='Neu' WHERE id=?", (bid,))
    info = search.guided(bid, fresh=False)["book"]
    assert info["narrator"] == "Neu" and info["lang"] == "en" and info["release_date"] == "2014-07-08" and info["sequence"] == "1"


def test_hidden_hit_is_marked_skipped_by_automation_and_expires(monkeypatch):
    """«1 Monat ausblenden»: Treffer bleibt in der Antwort (markiert), die Automatik startet ihn nicht, nach Ablauf wieder normal."""
    db.init()
    c = db.conn()
    bid = c.execute("INSERT INTO book(lang, title, author, owned, runtime_min) VALUES('en','Half a King','Joe Abercrombie',0,600)").lastrowid
    hits = [{"guid": "h1", "source": "usenet", "title": "Joe Abercrombie - Half a King", "indexer": "X", "size": 300_000_000}]
    monkeypatch.setattr(usenet, "configured", lambda: True)
    monkeypatch.setattr(usenet, "search", lambda book, enough=None: ([dict(h) for h in hits], []))
    monkeypatch.setattr(torrent, "configured", lambda: False)
    monkeypatch.setattr(search, "active_download", lambda book_id: None)
    grabbed = []
    monkeypatch.setattr(search, "grab", lambda book_id, r, auto=False: grabbed.append(r["guid"]))
    row = c.execute("SELECT id, title, sequence FROM book WHERE id=?", (bid,)).fetchone()
    assert search.guided(bid)["results"][0]["verdict"] == "sicher"

    until = search.hide(bid, "h1")
    for res in (search.guided(bid, fresh=False), search.guided(bid)):
        assert res["results"][0]["hidden_until"] == until
    assert search.auto_one(row)["result"] == "none" and not grabbed
    assert search.best_sure(search.guided(bid, fresh=False)["results"]) is None  # gleiche Wahl im Suchlauf auto_run

    c.execute("UPDATE book_hide SET until='2000-01-01T00:00:00+00:00' WHERE book_id=?", (bid,))
    assert "hidden_until" not in search.guided(bid, fresh=False)["results"][0]
    assert search.auto_one(row)["result"] == "started" and grabbed == ["h1"]
    search.unhide(bid, "h1")
    assert not c.execute("SELECT 1 FROM book_hide WHERE book_id=?", (bid,)).fetchone()


def test_hidden_unsure_hit_does_not_list_the_band(monkeypatch):
    db.init()
    c = db.conn()
    bid = c.execute("INSERT INTO book(lang, title, author, owned) VALUES('en','Half a King','Joe Abercrombie',0)").lastrowid
    monkeypatch.setattr(usenet, "configured", lambda: True)
    monkeypatch.setattr(usenet, "search", lambda book, enough=None: ([{"guid": "u1", "source": "usenet", "title": "Joe Abercrombie - Half a King",
                                                                        "indexer": "X", "size": 300_000_000}], []))
    monkeypatch.setattr(torrent, "configured", lambda: False)
    assert search.open_unsure(search.guided(bid)["results"]) == 1
    search.hide(bid, "u1")
    assert search.open_unsure(search.guided(bid)["results"]) == 0


def test_same_size_as_runtime_failure_is_never_sure(monkeypatch):
    """Dieselbe Aufnahme unter anderem Namen: Grösse bis 2 % wie ein an der Laufzeit durchgefallener Download."""
    db.init()
    c = db.conn()
    bid = c.execute("INSERT INTO book(lang, title, author, owned, runtime_min) VALUES('en','Half a King','Joe Abercrombie',0,600)").lastrowid
    hits = [{"guid": "t1", "source": "usenet", "title": "Joe Abercrombie - Half a King", "indexer": "X", "size": 300_000_000},
            {"guid": "t2", "source": "usenet", "title": "Joe Abercrombie - Half a King", "indexer": "X", "size": 500_000_000}]
    monkeypatch.setattr(usenet, "configured", lambda: True)
    monkeypatch.setattr(usenet, "search", lambda book, enough=None: ([dict(h) for h in hits], []))
    monkeypatch.setattr(torrent, "configured", lambda: False)
    assert {r["guid"]: r["verdict"] for r in search.guided(bid)["results"]} == {"t1": "sicher", "t2": "sicher"}
    c.execute("INSERT INTO download(book_id, source, release_title, guid, size, marker, state, checks, created, updated) VALUES(?,?,?,?,?,?,?,?,?,?)",
              (bid, "usenet", "anders", "alt", 303_000_000, f"abw-take-{bid}", "rejected",
               '[{"name": "Laufzeit", "status": "fail", "text": "7 h 45 min, Audible nennt 10 h"}]', "2026", "2026"))
    res = {r["guid"]: r for r in search.guided(bid, fresh=False)["results"]}
    assert res["t1"]["verdict"] != "sicher" and res["t1"]["reasons"][0]["text"].startswith("Gleiche Grösse")
    assert res["t2"]["verdict"] == "sicher"
    assert search.best_sure(search.guided(bid, fresh=False)["results"])["guid"] == "t2"


def test_band_waits_while_a_bundle_from_its_hits_loads_for_another_band():
    """Ein Sammelband 1-3, der für Band 1 lädt, nimmt Band 2 aus «Treffer wählen». Scheitert er, ist Band 2 wieder da.
    Band 4 liegt ausserhalb des Bereichs, Band 3 hat den Sammelband als verworfen: beide bleiben sichtbar."""
    import json
    db.init()
    c = db.conn()
    sid = c.execute("INSERT INTO series(name, norm) VALUES('Collection Series','collection series')").lastrowid
    ed = c.execute("INSERT OR REPLACE INTO edition(series_id, lang, name, norm) VALUES(?,'en','Collection Series','collection series')", (sid,)).lastrowid
    one, two, three, four = (c.execute("INSERT INTO book(lang, title, author, owned, edition_id, sequence) VALUES('en',?,'Collection Author',0,?,?)",
                                       (f"Band {n}", ed, str(n))).lastrowid for n in (1, 2, 3, 4))
    for bid in (one, two, three, four):  # Reste früherer Tests mit derselben ID
        c.execute("DELETE FROM download WHERE book_id=?", (bid,))
    c.execute("DELETE FROM download WHERE guid='pack'")
    for bid, verdict in ((two, "unsicher"), (three, "verworfen"), (four, "unsicher")):
        c.execute("INSERT OR REPLACE INTO book_search(book_id, attempts, last_search, last_result, hits, unsure) VALUES(?,1,'2026','unsure',2,1)", (bid,))
        c.execute("INSERT OR REPLACE INTO book_result(book_id, searched_at, payload) VALUES(?,?,?)", (bid, "2026", json.dumps({"results": [
            {"guid": "pack", "title": "Collection 1-3", "verdict": verdict, "bundle": [1, 3]}, {"guid": f"single-{bid}", "title": f"Band {bid}", "verdict": "unsicher"}]})))
    listed = lambda: {r["book_id"] for r in search.unsure_books()}
    assert {two, three, four} <= listed()
    dl = c.execute("INSERT INTO download(book_id, source, release_title, guid, marker, state, bundle, created, updated) VALUES(?,?,?,?,?,?,?,?,?)",
                   (one, "usenet", "Collection 1-3", "pack", "abw-test-bundle", "downloading", "[1, 3]", "2026", "2026")).lastrowid
    assert two not in listed() and {three, four} <= listed()
    c.execute("UPDATE download SET state='failed' WHERE id=?", (dl,))
    assert two in listed()


def test_collection_without_range_hides_every_band_of_its_edition_that_lists_it():
    """«Complete Collection» ohne Bandnummern: jeder Band der Fassung mit diesem Treffer wartet. Ein Einzeltitel sperrt nichts."""
    import json
    db.init()
    c = db.conn()
    sid = c.execute("INSERT INTO series(name, norm) VALUES('Detective Series','detective series')").lastrowid
    ed = c.execute("INSERT OR REPLACE INTO edition(series_id, lang, name, norm) VALUES(?,'en','Detective Series','detective series')", (sid,)).lastrowid
    one, two, nine = (c.execute("INSERT INTO book(lang, title, author, owned, edition_id, sequence) VALUES('en',?,'Detective Author',0,?,?)",
                                (f"Case {n}", ed, str(n))).lastrowid for n in (1, 2, 9))
    for bid in (one, two, nine):
        c.execute("DELETE FROM download WHERE book_id=?", (bid,))
    c.execute("DELETE FROM download WHERE guid IN ('complete','single')")
    for bid in (two, nine):
        c.execute("INSERT OR REPLACE INTO book_search(book_id, attempts, last_search, last_result, hits, unsure) VALUES(?,1,'2026','unsure',2,1)", (bid,))
        c.execute("INSERT OR REPLACE INTO book_result(book_id, searched_at, payload) VALUES(?,?,?)", (bid, "2026", json.dumps({"results": [
            {"guid": "complete", "title": "Detective Mystery Collection (Complete)", "verdict": "unsicher"}, {"guid": "single", "title": "Case 1", "verdict": "unsicher"}]})))
    listed = lambda: {r["book_id"] for r in search.unsure_books()}
    dl = c.execute("INSERT INTO download(book_id, source, release_title, guid, marker, state, created, updated) VALUES(?,?,?,?,?,?,?,?)",
                   (one, "usenet", "Case 1 - Detective Author [MP3]", "single", "abw-test-single", "downloading", "2026", "2026")).lastrowid
    assert {two, nine} <= listed()
    c.execute("UPDATE download SET guid='complete', release_title='Detective Mystery Collection (Complete) - Detective Author' WHERE id=?", (dl,))
    assert not {two, nine} & listed()
    c.execute("UPDATE download SET state='rejected' WHERE id=?", (dl,))
    assert {two, nine} <= listed()


def test_band_waits_while_its_best_or_strong_hit_loads_for_another_band():
    """Dasselbe Buch in zwei Reihen: lädt der beste Treffer (oder einer ab 80 Punkten) für den anderen Band, wartet dieser.
    Lädt nur ein schwächerer Treffer, bleibt er sichtbar; nach dem Scheitern ist er wieder da."""
    import json
    from abw import scoring
    db.init()
    c = db.conn()
    me = c.execute("INSERT INTO book(lang, title, author, owned) VALUES('en','Table Cards','Twin Author',0)").lastrowid
    other = c.execute("INSERT INTO book(lang, title, author, owned) VALUES('en','Table Cards','Twin Author',0)").lastrowid
    for bid in (me, other):
        c.execute("DELETE FROM download WHERE book_id=?", (bid,))
    c.execute("DELETE FROM download WHERE guid IN ('top','weak')")
    c.execute("INSERT OR REPLACE INTO book_search(book_id, attempts, last_search, last_result, hits, unsure) VALUES(?,1,'2026','unsure',2,2)", (me,))
    c.execute("INSERT OR REPLACE INTO book_result(book_id, searched_at, payload) VALUES(?,?,?)", (me, "2026", json.dumps({"results": [
        {"guid": "top", "title": "top", "verdict": "unsicher", "score": 60, "reasons": []},
        {"guid": "weak", "title": "weak", "verdict": "unsicher", "score": 45, "reasons": []}]})))
    scores = {"top": 60, "weak": 45}
    orig = scoring.score
    scoring.score = lambda book, r, siblings: {"score": scores[r["guid"]], "verdict": "unsicher", "reasons": []}
    try:
        listed = lambda: me in {r["book_id"] for r in search.unsure_books()}
        dl = c.execute("INSERT INTO download(book_id, source, release_title, guid, marker, state, created, updated) VALUES(?,?,?,?,?,?,?,?)",
                       (other, "torrent", "Table Cards - Twin Author", "weak", "abw-test-twin", "downloading", "2026", "2026")).lastrowid
        assert listed()
        search._scored.clear()  # andere Regeln bei gleichen Eingaben: gibt es im Betrieb nur nach einem Neustart
        scores["weak"] = 85  # stark genug, auch wenn ein anderer gleich gut oder besser wäre
        assert not listed()
        search._scored.clear()
        scores["weak"] = 45
        c.execute("UPDATE download SET guid='top' WHERE id=?", (dl,))
        assert not listed()
        c.execute("UPDATE download SET state='imported' WHERE id=?", (dl,))
        assert listed()
        c.execute("UPDATE download SET state='failed' WHERE id=?", (dl,))
        assert listed()
    finally:
        scoring.score = orig


def test_recognised_pack_without_range_is_never_filed_as_one_band():
    import json
    import pytest
    db.init()
    c = db.conn()
    bid = c.execute("INSERT INTO book(lang, title, author, owned) VALUES('en','Lone Case','Detective Author',0)").lastrowid
    checks = [{"name": "Laufzeit", "status": "fail", "kind": "pack", "volumes": 11, "text": "Sammelpack" + search.PACK_UNSPLIT_TEXT}]
    dl = c.execute("INSERT INTO download(book_id, source, release_title, guid, marker, state, checks, created, updated) VALUES(?,?,?,?,?,?,?,?,?)",
                   (bid, "usenet", "Complete Collection", "g-pack", "abw-test-pack", "review", json.dumps(checks), "2026", "2026")).lastrowid
    with pytest.raises(ValueError, match="Sammelband"):
        search.import_download(dl)
