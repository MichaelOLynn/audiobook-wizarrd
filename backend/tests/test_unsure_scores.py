"""«Treffer wählen»: die Bewertung der gespeicherten Treffer wird geteilt, alles andere ist bei jedem Aufruf frisch."""
import json
import threading
import time

import pytest

from abw import db, scoring, search


@pytest.fixture
def case(monkeypatch):
    """Ein Band mit zwei unsicheren Treffern; der bessere lädt gerade für einen anderen Band. Zählt die Bewertungen."""
    db.init()
    c = db.conn()
    for t in ("download", "book_search", "book_result", "book_reject", "book_hide"):
        c.execute(f"DELETE FROM {t}")
    search._scored.clear()
    sid = c.execute("INSERT INTO series(name, norm) VALUES('Score Series','score series')").lastrowid
    ed = c.execute("INSERT OR REPLACE INTO edition(series_id, lang, name, norm) VALUES(?,'en','Score Series',?)", (sid, f"score series {sid}")).lastrowid
    me = c.execute("INSERT INTO book(lang, title, author, owned, edition_id, sequence) VALUES('en','Quiet Harbour','Some Author',0,?,'1')", (ed,)).lastrowid
    sibling = c.execute("INSERT INTO book(lang, title, author, owned, edition_id, sequence) VALUES('en','Loud Harbour','Some Author',0,?,'2')", (ed,)).lastrowid
    other = c.execute("INSERT INTO book(lang, title, author, owned) VALUES('en','Other Book','Some Author',0)").lastrowid
    hits = [{"guid": g, "title": f"Quiet Harbour {g}", "verdict": "unsicher", "score": 50, "reasons": []} for g in ("top", "weak")]
    c.execute("INSERT INTO book_search(book_id, attempts, last_search, last_result, hits, unsure) VALUES(?,1,'2026','unsure',2,2)", (me,))
    c.execute("INSERT INTO book_result(book_id, searched_at, payload) VALUES(?,'2026',?)", (me, json.dumps({"results": hits})))
    dl = c.execute("INSERT INTO download(book_id, source, release_title, guid, marker, state, progress, created, updated)"
                   " VALUES(?,'usenet','Quiet Harbour','top','abw-test-scores','downloading',0.1,'2026','2026')", (other,)).lastrowid
    calls = []

    def score(book, release, siblings):
        calls.append(release["guid"])
        return {"score": 60 if release["guid"] == "top" else 58, "verdict": "unsicher", "reasons": [{"points": 1, "text": "x"}]}
    monkeypatch.setattr(scoring, "score", score)
    yield {"c": c, "me": me, "sibling": sibling, "ed": ed, "dl": dl, "calls": calls,
           "listed": lambda: me in {r["book_id"] for r in search.unsure_books()}}
    c.execute("DELETE FROM download WHERE marker LIKE 'abw-test-scores%'")
    search._scored.clear()


def test_concurrent_callers_score_once(case, monkeypatch):
    c, fast = case["c"], scoring.score
    c.execute("UPDATE download SET guid='weak' WHERE id=?", (case["dl"],))  # der schwächere lädt: der Band bleibt sichtbar

    def slow(*args):
        time.sleep(0.05)
        return fast(*args)
    monkeypatch.setattr(scoring, "score", slow)
    start, out = threading.Barrier(8), []

    def call():
        start.wait(10)
        out.append(search.unsure_books())
    threads = [threading.Thread(target=call, daemon=True) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(10)
    assert len(out) == 8 and out[0] and all(r == out[0] for r in out) and case["calls"] == ["top", "weak"]
    # andere Spalten (Abzeichen in der Seitenleiste): dieselbe Bewertung
    assert search.unsure_books("b.id book_id") == [{"book_id": case["me"]}] and len(case["calls"]) == 2


def test_download_progress_does_not_score_again(case):
    assert not case["listed"]()
    case["c"].execute("UPDATE download SET progress=0.9, updated='2027' WHERE id=?", (case["dl"],))
    assert not case["listed"]() and len(case["calls"]) == 2


def test_decisions_and_downloads_count_at_once_without_scoring_again(case):
    c, me = case["c"], case["me"]
    assert not case["listed"]()
    c.execute("INSERT INTO book_reject(book_id, guid, at) VALUES(?,'top','2026')", (me,))  # 60 - 5: nicht mehr der beste
    assert case["listed"]()
    c.execute("DELETE FROM book_reject WHERE book_id=?", (me,))
    assert not case["listed"]()
    failed = c.execute("INSERT INTO download(book_id, source, release_title, guid, marker, state, created, updated)"
                       " VALUES(?,'usenet','R','top','abw-test-scores-2','failed','2026','2026')", (me,)).lastrowid
    assert case["listed"]()
    c.execute("DELETE FROM download WHERE id=?", (failed,))
    assert not case["listed"]()
    c.execute("UPDATE download SET state='failed' WHERE id=?", (case["dl"],))
    assert case["listed"]()
    search.dismiss(me)
    assert not case["listed"]()
    assert len(case["calls"]) == 2


@pytest.mark.parametrize("sql", [
    "UPDATE book SET runtime_min=600 WHERE id=:me",
    "UPDATE book SET title='Silent Harbour' WHERE id=:sibling",
    "UPDATE book SET sequence='3', audible_min=500 WHERE id=:sibling",
    "UPDATE edition SET name='Score Saga' WHERE id=:ed",
    "UPDATE edition SET narr='Some Narrator' WHERE id=:ed",
    "UPDATE book_result SET payload=replace(payload, 'Quiet Harbour weak', 'Quiet Harbour weak 64k') WHERE book_id=:me",
])
def test_changed_input_scores_again(case, sql):
    case["listed"]()
    assert case["c"].execute(sql, {k: case[k] for k in ("me", "sibling", "ed")}).rowcount == 1
    case["listed"]()
    assert len(case["calls"]) == 4


def test_change_during_scoring_is_seen_by_the_next_call(case, monkeypatch):
    """Eine andere Verbindung schreibt, während gerechnet wird: das alte Ergebnis gilt nicht für die neuen Treffer."""
    good, wrote = scoring.score, []

    def write():
        wrote.append(db.conn().execute("UPDATE book_result SET payload=replace(payload, ' weak', ' weak new')").rowcount)

    def score(*args):
        if not wrote:
            t = threading.Thread(target=write, daemon=True)
            t.start()
            t.join(10)
        return good(*args)
    monkeypatch.setattr(scoring, "score", score)
    case["listed"]()
    assert wrote == [1] and len(case["calls"]) == 2
    case["listed"]()
    assert len(case["calls"]) == 4


def test_failed_scoring_is_not_kept(case, monkeypatch):
    good = scoring.score

    def broken(*args):
        raise RuntimeError("kaputt")
    monkeypatch.setattr(scoring, "score", broken)
    with pytest.raises(RuntimeError):
        search.unsure_books()
    assert not search._scored and not search._unsure_lock.locked()
    monkeypatch.setattr(scoring, "score", good)
    assert not case["listed"]() and len(case["calls"]) == 2


def test_callers_cannot_change_the_kept_scores(case):
    case["c"].execute("UPDATE download SET guid='weak' WHERE id=?", (case["dl"],))
    first = search.unsure_books()
    want = [dict(r) for r in first]
    assert first and len(case["calls"]) == 2
    first[0].update(cover="x", users=["y"], title="z")
    first.clear()
    assert search.unsure_books() == want and len(case["calls"]) == 2


def test_scores_of_books_no_longer_listed_are_dropped(case):
    case["listed"]()
    assert set(search._scored) == {case["me"]}
    search._bundle_busy([case["sibling"]])
    assert not search._scored
