"""MCP-Server: Handshake, Werkzeugliste, Aufrufe, Schreiben nur nach Freischaltung."""
import json

from fastapi.testclient import TestClient

from abw import audible, db, i18n, library, mcp
from abw.api import app


def rpc(c, method, params=None, rid=1):
    return c.post("/api/mcp", json={"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}}).json()


def test_mcp_sprache():
    """Ohne Sprachangabe Englisch (GitHub #24), sonst ?lang= oder die Kopfzeilen; Texte und Fehler in derselben Sprache."""
    db.init()
    c = TestClient(app)
    tools = {t["name"]: t for t in rpc(c, "tools/list")["result"]["tools"]}
    assert tools["find_series"]["description"].startswith("Search the library")
    assert tools["find_series"]["inputSchema"]["properties"]["query"]["description"] == "Part of the series or author name"
    assert rpc(c, "initialize")["result"]["instructions"].startswith("AudioBook Wizarrd audiobook library")
    assert rpc(c, "gibtsnicht")["error"]["message"] == "Method not supported: gibtsnicht"
    de = c.post("/api/mcp?lang=de", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).json()
    assert next(t for t in de["result"]["tools"] if t["name"] == "find_series")["description"].startswith("Serien der Bibliothek")
    fr = c.post("/api/mcp", headers={"Accept-Language": "fr-CH,fr;q=0.9"}, json={"jsonrpc": "2.0", "id": 1, "method": "initialize"}).json()
    assert fr["result"]["instructions"].startswith("Bibliothèque de livres audio")
    for t in (mcp.TOOLS[k] for k in mcp.TOOLS):
        assert i18n.tr(t["description"], "en") != t["description"]


def test_mcp(monkeypatch):
    db.init()
    c = TestClient(app)
    init = rpc(c, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}})
    assert init["result"]["serverInfo"]["name"] == "audiobook-wizarrd"
    assert c.post("/api/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"}).status_code == 202
    db.set_setting("mcp_write", "0")
    names = {t["name"] for t in rpc(c, "tools/list")["result"]["tools"]}
    assert "find_series" in names and "add_wish" not in names
    stats = rpc(c, "tools/call", {"name": "library_stats", "arguments": {}})["result"]
    assert not stats["isError"] and "books_owned" in json.loads(stats["content"][0]["text"])
    assert rpc(c, "tools/call", {"name": "add_wish", "arguments": {"asin": "B0X", "lang": "en"}})["error"]["code"] == -32602
    bad = rpc(c, "tools/call", {"name": "series_missing", "arguments": {"series_id": 999999}})["result"]
    assert bad["isError"]
    monkeypatch.setattr(audible, "search", lambda q, lang: [{"asin": "B0SUCHE001", "title": "Treffer", "author": "A"}])
    hits = json.loads(rpc(c, "tools/call", {"name": "search_audible", "arguments": {"query": "x"}})["result"]["content"][0]["text"])
    assert hits[0]["asin"] == "B0SUCHE001" and hits[0]["owned"] is False
    db.set_setting("mcp_write", "1")
    added = []
    monkeypatch.setattr(library, "add", lambda item, uid: added.append(item) or {"ok": True})
    r = rpc(c, "tools/call", {"name": "add_wish", "arguments": {"asin": "B0SUCHE001", "lang": "en"}})["result"]
    assert not r["isError"] and added[0]["asin"] == "B0SUCHE001"
    r = rpc(c, "tools/call", {"name": "add_wish", "arguments": {"asin": "B0SUCHE001"}})["result"]
    assert r["isError"] and r["content"][0]["text"] == "Missing value: lang"
    db.set_setting("mcp_write", "0")
    assert rpc(c, "gibtsnicht")["error"]["code"] == -32601


def _call(name, args, user):
    from abw import mcp
    r = mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}}, user, lambda uid: {}, lambda: [])
    if "error" in r:
        return None, r["error"]["message"]
    text = r["result"]["content"][0]["text"]
    return (None, text) if r["result"]["isError"] else (json.loads(text), None)


def test_mcp_hits_pick_decline_hide(monkeypatch):
    from abw import mcp, search, usenet, torrent
    db.init()
    c = db.conn()
    admin, member = {"id": 1, "name": "A", "role": "admin", "key": "Hermes"}, {"id": 2, "name": "B", "role": "user"}
    bid = c.execute("INSERT INTO book(lang, title, author, owned) VALUES('en','Half a King','Joe Abercrombie',0)").lastrowid
    hits = [{"guid": f"m{i}", "source": "usenet", "title": "Joe Abercrombie - Half a King", "indexer": "X", "size": 300_000_000} for i in range(3)]
    monkeypatch.setattr(usenet, "configured", lambda: True)
    monkeypatch.setattr(usenet, "search", lambda book, enough=None: ([dict(h) for h in hits], []))
    monkeypatch.setattr(torrent, "configured", lambda: False)

    for t in ("book_result", "book_search", "book_reject", "book_hide", "download"):  # Reste früherer Tests mit derselben Nummer
        c.execute(f"DELETE FROM {t} WHERE book_id=?", (bid,))
    # Ohne gespeicherte Suche: Fehler, keine neue Suche
    assert "keine gespeicherte Suche" in _call("book_hits", {"book_id": bid}, admin)[1]
    search.guided(bid)
    c.execute("INSERT INTO book_search(book_id, attempts, last_search, last_result, hits, unsure) VALUES(?,1,'2026','unsure',3,3)", (bid,))
    monkeypatch.setattr(usenet, "search", lambda book, enough=None: (_ for _ in ()).throw(AssertionError("neu gesucht")))

    # Treffer nur für Administratoren, Wählen nur mit eigenem Schalter
    db.set_setting("mcp_pick", "0")
    assert {t["name"] for t in mcp.tool_list(member)} & {"unsure_books", "book_hits", "pick_hit"} == set()
    names = {t["name"] for t in mcp.tool_list(admin)}
    assert {"unsure_books", "book_hits"} <= names and "pick_hit" not in names
    assert _call("pick_hit", {"book_id": bid, "guid": "m0"}, admin)[0] is None
    assert _call("book_hits", {"book_id": bid}, member)[0] is None
    assert any(b["book_id"] == bid for b in _call("unsure_books", {}, admin)[0])
    out = _call("book_hits", {"book_id": bid}, admin)[0]
    h = out["hits"][0]
    assert out["book"]["title"] == "Half a King" and h["size_mb"] == 300 and h["verdict"] == "unsicher" and h["reasons"] and "links" not in h

    db.set_setting("mcp_pick", "1")
    db.set_setting("mcp_pick_daily", "1")
    assert "pick_hit" in {t["name"] for t in mcp.tool_list(admin)} and "pick_hit" not in {t["name"] for t in mcp.tool_list(member)}
    assert "gibt es in der gespeicherten Suche nicht" in _call("pick_hit", {"book_id": bid, "guid": "fremd"}, admin)[1]
    # Ausblenden und wieder einblenden; ausgeblendet wird nicht geladen
    assert _call("hide_hit", {"book_id": bid, "guid": "m1"}, admin)[0]["hidden_until"]
    assert "ausgeblendet" in _call("pick_hit", {"book_id": bid, "guid": "m1"}, admin)[1]
    assert _call("hide_hit", {"book_id": bid, "guid": "m1", "undo": True}, admin)[0] == {"hidden": False}
    # Ablehnen einzelner Treffer: der Band bleibt gelistet, solange ein unsicherer offen ist
    r = _call("decline_hits", {"book_id": bid, "guids": ["m2"]}, admin)[0]
    assert r == {"declined": 1, "open_unsure": 2} and search._listed(bid)

    grabbed = []
    monkeypatch.setattr(search, "grab", lambda book_id, rel: grabbed.append(rel) or c.execute(
        "INSERT INTO download(book_id, source, release_title, guid, marker, state, created, updated) VALUES(?,?,?,?,?,?,datetime('now'),datetime('now'))",
        (book_id, rel["source"], rel["title"], rel["guid"], "abw-mcp-test", "queued")).lastrowid)
    r = _call("pick_hit", {"book_id": bid, "guid": "m0"}, admin)[0]
    assert r["picks_left"] == 0 and grabbed[0]["guid"] == "m0" and grabbed[0]["score"] == h["score"]
    assert c.execute("SELECT picked_by FROM download WHERE id=?", (r["download_id"],)).fetchone()[0] == "Hermes"
    assert "Tageslimit" in _call("pick_hit", {"book_id": bid, "guid": "m1"}, admin)[1]
    db.set_setting("mcp_pick", "0")


def test_mcp_pick_history_separates_outcomes():
    from abw import mcp
    db.init()
    c = db.conn()
    bid = c.execute("INSERT INTO book(lang, title, author, owned) VALUES('de','Die Kleptomanin','Agatha Christie',0)").lastrowid
    rows = [("done", 0, 65, None, None), ("rejected", 0, 60, "Gesprochen wird Englisch, gesucht ist Deutsch", None),
            ("failed", 0, 55, "Tot: keine Quelle", None), ("done", 1, 90, None, None), ("rejected", 0, 50, "Nicht besser als das Buch im Bestand", 1)]
    for i, (state, auto, score, err, rep) in enumerate(rows):
        c.execute("INSERT INTO download(book_id, source, release_title, guid, marker, state, auto, score, reasons, error, replaces, created, updated)"
                  " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", (bid, "usenet", f"Agatha.Christie.-.Die.Kleptomanin.{i}", f"h{i}", f"abw-hist-{bid}-{i}",
                                                       state, auto, score, '[{"points": 40, "text": "Titel passt"}]', err, rep, "2026-11-20", "2026-11-20"))
    mine = lambda h: [x for x in h["cases"] if x["book"]["title"] == "Die Kleptomanin"]
    got = mine(mcp.history())
    assert [x["result"] for x in got] == ["durchgefallen", "bestanden"]  # ohne technisch gescheitert, Upgrade, Automatik
    assert got[0]["why"].startswith("Gesprochen") and got[0]["reasons_then"] == ["+40 Titel passt"] and got[0]["by"] == "von Hand"
    assert len(mine(mcp.history(include_failed=True))) == 3
    assert [x["result"] for x in mine(mcp.history(scope="all", outcome="passed"))] == ["bestanden", "bestanden"]
    c.execute("UPDATE download SET reasons='[\"Titel passt\"]' WHERE guid='h3' AND book_id=?", (bid,))  # älteres Format
    assert mine(mcp.history(scope="all", outcome="passed"))[0]["reasons_then"] == ["Titel passt"]
    admin = {"id": 1, "name": "A", "role": "admin"}
    assert "pick_history" in {t["name"] for t in mcp.tool_list(admin)} and "pick_history" not in {t["name"] for t in mcp.tool_list({"id": 2, "role": "user"})}
