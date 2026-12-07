"""MCP-Server (Model Context Protocol) für KI-Assistenten wie Claude: Was fehlt in Serie X? Was erscheint bald?
Meldungen lesen, im Audible-Katalog suchen, und auf Wunsch Bücher hinzufügen oder unter «Treffer wählen» entscheiden.

Übertragung: «Streamable HTTP» unter POST /api/mcp (JSON-RPC 2.0, Antwort als JSON). Anmeldung mit einem API-Schlüssel
(`Authorization: Bearer abw_…`), die Rechte sind die des Benutzers. Standard nur lesend; Werkzeuge, die etwas ändern,
schaltet ein Administrator unter Einstellungen frei (`mcp_write` für Wünsche, `mcp_pick` für Treffer).
Beschreibungen und Fehlermeldungen kommen in der Sprache der Anfrage (`?lang=`, X-ABW-Lang oder Accept-Language), ohne Angabe
auf Englisch: KI-Assistenten schicken meist keine Sprache mit.
Treffer sieht und wählt nur ein Schlüssel eines Administrators, wie in der Oberfläche. Gewählt wird nur aus der gespeicherten
Trefferliste eines Bandes; die Quellen fragt der MCP-Server nie neu (API-Limits der Indexer).
"""
import json
from datetime import date, timedelta

from . import __version__, activity, audible, config, db, i18n, library, metrics, notifications, scoring, search

PROTOCOL = "2025-06-18"

TOOLS = {
    "find_series": {
        "description": "Serien der Bibliothek nach Name oder Autor suchen. Liefert je Serie die Sprachfassungen mit Bänden im Bestand, fehlenden und angekündigten Bänden.",
        "schema": {"type": "object", "properties": {"query": {"type": "string", "description": "Teil des Serien- oder Autornamens"}}, "required": ["query"]},
    },
    "series_missing": {
        "description": "Fehlende und angekündigte Bände einer Serie (id aus find_series), mit Erscheinungsdatum und Stand.",
        "schema": {"type": "object", "properties": {"series_id": {"type": "integer"}}, "required": ["series_id"]},
    },
    "upcoming": {
        "description": "Angekündigte Hörbücher der nächsten Tage, standardmässig nur markierte Serien und Autoren des Benutzers.",
        "schema": {"type": "object", "properties": {"days": {"type": "integer", "default": 60}, "only_followed": {"type": "boolean", "default": True}}},
    },
    "notifications": {
        "description": "Die neuesten Meldungen des Benutzers (neu im Bestand, angekündigt, erschienen, Empfehlungen).",
        "schema": {"type": "object", "properties": {"limit": {"type": "integer", "default": 20}, "unread_only": {"type": "boolean", "default": False}}},
    },
    "library_stats": {
        "description": "Kennzahlen: Bücher im Bestand, fehlende Bände, laufende Downloads, offene Prüfungen, Hörstunden der Woche, nächste Erscheinung.",
        "schema": {"type": "object", "properties": {}},
    },
    "search_audible": {
        "description": "Im Audible-Katalog suchen (Titel, Autor, Serie). Liefert ASIN, Sprache und ob es schon im Bestand ist.",
        "schema": {"type": "object", "properties": {"query": {"type": "string"}, "lang": {"type": "string", "enum": list(config.CONTENT_LANGS), "default": "en"}}, "required": ["query"]},
    },
    "add_wish": {
        "description": "Buch oder Serie aus dem Audible-Katalog (ASIN aus search_audible) zur Bibliothek hinzufügen; ABW sucht es dann mit Vorrang. Ändert Daten.",
        "schema": {"type": "object", "properties": {"asin": {"type": "string"}, "lang": {"type": "string", "enum": list(config.CONTENT_LANGS)},
                                                   "kind": {"type": "string", "enum": ["book", "series"], "default": "book"}, "title": {"type": "string"}},
                   "required": ["asin", "lang"]},
        "write": "mcp_write",
    },
    "unsure_books": {
        "description": "Bände unter «Treffer wählen»: fehlende Bände, für die die Suche nur unsichere Treffer fand. Mit Zahl der offenen Treffer und wer das Buch gewünscht hat.",
        "schema": {"type": "object", "properties": {}},
        "admin": True,
    },
    "book_hits": {
        "description": "Gespeicherte Treffer eines Bandes (book_id aus unsure_books), nach den heutigen Regeln bewertet: Titel, Quelle, Grösse in MB, Alter, "
                       "Punkte (0 bis 100), Urteil sicher/unsicher/verworfen und die einzelnen Gründe. Dazu der gesuchte Band mit Laufzeit laut Audible "
                       "und Sprecher. Sucht nicht neu.",
        "schema": {"type": "object", "properties": {"book_id": {"type": "integer"}}, "required": ["book_id"]},
        "admin": True,
    },
    "pick_history": {
        "description": "Frühere Entscheidungen zum Lernen: gewählte Treffer mit Punkten und Gründen beim Start, Bewertung nach heutigen Regeln "
                       "und Ergebnis der Ankunftsprüfung (bestanden, durchgefallen mit Grund, von Hand verworfen). Technisch gescheiterte Downloads "
                       "(tote NZB, keine Quelle) sagen nichts über den Treffer und fehlen, ausser mit include_failed. Qualitäts-Upgrades fehlen. "
                       "scope: unsure = von Hand gewählt unter 70 Punkten (Standard), manual = alles von Hand, all = auch Automatik. "
                       "declined=true liefert stattdessen abgelehnte Treffer (ohne Prüfergebnis).",
        "schema": {"type": "object", "properties": {"scope": {"type": "string", "enum": ["unsure", "manual", "all"], "default": "unsure"},
                                                   "outcome": {"type": "string", "enum": ["any", "passed", "rejected"], "default": "any"},
                                                   "include_failed": {"type": "boolean", "default": False}, "declined": {"type": "boolean", "default": False},
                                                   "limit": {"type": "integer", "default": 50}, "offset": {"type": "integer", "default": 0}}},
        "admin": True,
    },
    "pick_hit": {
        "description": "Einen Treffer aus book_hits laden (guid genau wie dort). Nur sichere und unsichere Treffer, keine verworfenen oder ausgeblendeten. "
                       "Nach dem Download prüft ABW den Band wie immer, bevor er abgelegt wird. Tageslimit gilt. Ändert Daten.",
        "schema": {"type": "object", "properties": {"book_id": {"type": "integer"}, "guid": {"type": "string"}}, "required": ["book_id", "guid"]},
        "write": "mcp_pick", "admin": True,
    },
    "decline_hits": {
        "description": "Treffer eines Bandes ablehnen: sie bekommen einen Abzug und werden nie automatisch geladen. Ohne guids alle unsicheren Treffer "
                       "(wie «Kein Treffer passt»). Der Band wird weiter gesucht. Ändert Daten.",
        "schema": {"type": "object", "properties": {"book_id": {"type": "integer"}, "guids": {"type": "array", "items": {"type": "string"}}}, "required": ["book_id"]},
        "write": "mcp_pick", "admin": True,
    },
    "hide_hit": {
        "description": "Einen Treffer einen Monat ausblenden: nicht in der Liste, nie automatisch geladen. Mit undo=true wieder einblenden. Ändert Daten.",
        "schema": {"type": "object", "properties": {"book_id": {"type": "integer"}, "guid": {"type": "string"}, "undo": {"type": "boolean", "default": False}},
                   "required": ["book_id", "guid"]},
        "write": "mcp_pick", "admin": True,
    },
}

HIT_FIELDS = ("guid", "title", "source", "indexer", "age_days", "grabs", "seeders", "language", "runtime_min", "score", "verdict",
              "bundle", "declined", "hidden_until")


def writable(switch: str = "mcp_write") -> bool:
    return db.setting(switch) == "1"


def allowed(name: str, user: dict | None) -> bool:
    t = TOOLS.get(name)
    return bool(t) and (not t.get("write") or writable(t["write"])) and (not t.get("admin") or (user or {}).get("role") == "admin")


def _tr_schema(schema, to: str):
    """Beschreibungen in einem Eingabeschema übersetzen (Werte wie enum bleiben)."""
    if isinstance(schema, dict):
        return {k: i18n.tr(v, to) if k == "description" else _tr_schema(v, to) for k, v in schema.items()}
    return schema


def tool_list(user: dict | None, to: str = "de") -> list[dict]:
    return [{"name": k, "description": i18n.tr(v["description"], to), "inputSchema": _tr_schema(v["schema"], to),
             "annotations": {"readOnlyHint": not v.get("write"), "destructiveHint": False}}
            for k, v in TOOLS.items() if allowed(k, user)]


def picks_today() -> int:
    """Von KI-Assistenten gestartete Downloads der letzten 24 Stunden."""
    return db.conn().execute("SELECT COUNT(*) FROM download WHERE picked_by IS NOT NULL AND " + activity._since("created"), ("-1 day",)).fetchone()[0]


def _stored(book_id: int) -> dict:
    """Gespeicherte Trefferliste, frisch bewertet. Ohne gespeicherte Suche ein Fehler statt einer neuen Suche."""
    if not db.conn().execute("SELECT 1 FROM book_result WHERE book_id=?", (book_id,)).fetchone():
        raise ValueError("Für diesen Band gibt es keine gespeicherte Suche")
    return search.guided(book_id, fresh=False)


def _hit(out: dict, guid: str) -> dict:
    r = next((r for r in out["results"] if r["guid"] == guid), None)
    if not r:
        raise ValueError("Diesen Treffer gibt es in der gespeicherten Suche nicht")
    return r


def _pick(book_id: int, guid: str, user: dict) -> dict:
    limit = int(db.setting("mcp_pick_daily") or 0)
    if picks_today() >= limit:
        raise PermissionError(f"Tageslimit erreicht: höchstens {limit} Downloads in 24 Stunden")
    r = _hit(_stored(book_id), guid)
    if r["verdict"] == "verworfen":
        raise ValueError("Verworfene Treffer werden nicht geladen")
    if r.get("hidden_until"):
        raise ValueError("Dieser Treffer ist ausgeblendet")
    did = search.grab(book_id, {k: r.get(k) for k in ("source", "guid", "title", "indexer", "size", "score", "reasons")})
    who = user.get("key") or user.get("name") or "KI"
    db.conn().execute("UPDATE download SET picked_by=? WHERE id=?", (who, did))
    return {"download_id": did, "title": r["title"], "score": r["score"], "verdict": r["verdict"], "picks_left": max(0, limit - picks_today())}


# Ergebnis eines Downloads aus Sicht der Trefferwahl
OUTCOME = {"done": "bestanden", "imported": "bestanden", "split": "bestanden (Sammelband aufgeteilt)", "rejected": "durchgefallen", "failed": "technisch gescheitert"}


def _reason(x) -> str:
    # Ältere Downloads speichern die Gründe als blossen Text
    return f"{x['points']:+} {x['text']}" if isinstance(x, dict) else str(x)


def _book_brief(book: dict) -> dict:
    return {k: book.get(k) for k in ("title", "author", "narrator", "series", "sequence", "lang", "runtime_min")}


def history(scope: str = "unsure", outcome: str = "any", include_failed: bool = False, limit: int = 50, offset: int = 0) -> dict:
    """Frühere Trefferwahlen mit Ergebnis der Prüfung, damit ein Assistent daraus lernen kann."""
    states = ["done", "imported", "split", "rejected"] + (["failed"] if include_failed else [])
    if outcome == "passed":
        states = ["done", "imported", "split"]
    elif outcome == "rejected":
        states = ["rejected"]
    where = ["d.parent_id IS NULL", "d.replaces IS NULL", f"d.state IN ({','.join('?' * len(states))})"]
    if scope != "all":
        where.append("(d.auto=0 OR d.picked_by IS NOT NULL)")
    if scope == "unsure":
        where.append("d.score < 70")
    sql = " WHERE " + " AND ".join(where)
    c = db.conn()
    total = c.execute("SELECT COUNT(*) FROM download d" + sql, states).fetchone()[0]
    rows = c.execute("SELECT d.* FROM download d" + sql + " ORDER BY d.id DESC LIMIT ? OFFSET ?",
                     (*states, min(max(int(limit), 1), 100), max(int(offset), 0))).fetchall()
    cases = []
    for d in rows:
        try:
            book, siblings = search.book_ctx(d["book_id"])
        except LookupError:
            continue
        rel = {"guid": d["guid"], "source": d["source"], "title": d["release_title"], "indexer": d["indexer"], "size": d["size"]}
        now = scoring.score(book, rel, siblings)
        result = "von Hand verworfen" if d["state"] == "rejected" and (d["error"] or "").startswith("Von Hand verworfen") else OUTCOME[d["state"]]
        fails = [f"{x['name']}: {x['text']}" for x in json.loads(d["checks"] or "[]") if x.get("status") not in ("ok", None)]
        cases.append({"book": _book_brief(book), "release_title": d["release_title"], "source": d["source"], "indexer": d["indexer"],
                      "size_mb": round((d["size"] or 0) / 1e6) or None, "started": d["created"][:10],
                      "by": f"KI ({d['picked_by']})" if d["picked_by"] else "Automatik" if d["auto"] else "von Hand",
                      "score_then": d["score"], "reasons_then": [_reason(x) for x in json.loads(d["reasons"] or "[]")],
                      "score_now": now["score"], "verdict_now": now["verdict"],
                      "result": result, "why": (d["error"] or "")[:300] or None, "checks_not_ok": fails[:6]})
    return {"total": total, "offset": offset, "cases": cases}


def declined_history(limit: int = 50, offset: int = 0) -> dict:
    """Von Hand abgelehnte Treffer mit Titel und Bewertung, soweit die gespeicherte Suche sie noch kennt."""
    c = db.conn()
    rows = c.execute("SELECT r.book_id, r.guid, r.at, p.payload FROM book_reject r LEFT JOIN book_result p ON p.book_id=r.book_id"
                     " ORDER BY r.at DESC LIMIT ? OFFSET ?", (min(max(int(limit), 1), 100), max(int(offset), 0))).fetchall()
    out = []
    for r in rows:
        hit = next((h for h in json.loads(r["payload"])["results"] if h["guid"] == r["guid"]), None) if r["payload"] else None
        if not hit:
            continue
        try:
            book, siblings = search.book_ctx(r["book_id"])
        except LookupError:
            continue
        now = scoring.score(book, hit, siblings)
        out.append({"book": _book_brief(book), "release_title": hit["title"], "source": hit.get("source"), "size_mb": round((hit.get("size") or 0) / 1e6) or None,
                    "declined": r["at"][:10], "score_now": now["score"], "verdict_now": now["verdict"],
                    "reasons_now": [f"{x['points']:+} {x['text']}" for x in now["reasons"]]})
    return {"total": c.execute("SELECT COUNT(*) FROM book_reject").fetchone()[0], "offset": offset, "cases": out}


def _decline(book_id: int, guids: list | None) -> dict:
    if not guids:
        return {"declined": search.dismiss(book_id)}
    out = _stored(book_id)
    for g in guids:
        _hit(out, g)
    c = db.conn()
    n = sum(c.execute("INSERT OR IGNORE INTO book_reject(book_id, guid, at) VALUES(?,?,?)", (book_id, g, search._now())).rowcount for g in guids)
    left = search.open_unsure(search.guided(book_id, fresh=False)["results"])
    # Wie «Kein Treffer passt»: ohne offenen unsicheren Treffer fällt der Band aus «Treffer wählen»
    c.execute("UPDATE book_search SET last_result=CASE WHEN ?=0 THEN 'none' ELSE last_result END, unsure=? WHERE book_id=? AND last_result='unsure'",
              (left, left, book_id))
    return {"declined": n, "open_unsure": left}


def _series_brief(s: dict) -> dict:
    eds = []
    for e in s["editions"]:
        eds.append({"lang": e["lang"], "name": e["name"], "monitored": bool(e["monitored"]), "owned": e["owned"],
                    "missing": e["missing"], "upcoming": e["upcoming"], "next_release": e.get("next_release")})
    return {"id": s["id"], "name": s["name"], "author": s.get("author"), "editions": eds}


def call(name: str, args: dict, user: dict, load, calendar) -> object:
    uid = user["id"]
    if name == "find_series":
        q = db.norm(args.get("query") or "")
        if len(q) < 2:
            raise ValueError("Suchtext zu kurz")
        hits = [s for s in load(uid).values() if q in db.norm(s["name"]) or q in db.norm(s.get("author") or "")]
        return [_series_brief(s) for s in hits[:20]]
    if name == "series_missing":
        s = load(uid).get(int(args["series_id"]))
        if not s:
            raise ValueError("Serie nicht gefunden")
        out = []
        for e in s["editions"]:
            for b, st in zip(e["_books"], e["_states"]):
                if st != "owned":
                    out.append({"lang": e["lang"], "edition": e["name"], "sequence": b["sequence"], "title": b["title"],
                                "release_date": b["release_date"], "state": st, "asin": b["asin"]})
        return {"series": s["name"], "books": out}
    if name == "upcoming":
        until = (date.today() + timedelta(days=int(args.get("days") or 60))).isoformat()
        f = notifications.follows(uid)
        series, authors = set(f["series"]), set(f["authors"])
        rows = [e for e in calendar(uid) if e["release_date"] and e["release_date"] <= until]
        if args.get("only_followed", True):
            rows = [e for e in rows if e["series_id"] in series or db.norm(e.get("author") or "") in authors]
        return [{k: e[k] for k in ("release_date", "series", "sequence", "title", "author", "lang", "series_id")} for e in rows[:100]]
    if name == "notifications":
        res = notifications.listing(uid, limit=min(int(args.get("limit") or 20), 100), unread_only=bool(args.get("unread_only")))
        return [{k: n[k] for k in ("kind", "title", "body", "created", "read_at")} for n in res["items"]]
    if name == "library_stats":
        return metrics.collect()
    if name == "search_audible":
        lang = args.get("lang") or "en"
        owned = {r["asin"] for r in db.conn().execute("SELECT asin FROM book WHERE owned=1 AND asin IS NOT NULL")}
        return [{"asin": b["asin"], "lang": lang, "title": b["title"], "author": b["author"], "series": b.get("series"),
                 "sequence": b.get("sequence"), "release_date": b.get("release_date"), "owned": b["asin"] in owned}
                for b in audible.search(args["query"], lang)[:15]]
    if not allowed(name, user):
        raise PermissionError("Dieses Werkzeug ist in ABW nicht freigeschaltet")
    if name == "add_wish":
        return library.add({"asin": args["asin"], "lang": args["lang"], "kind": args.get("kind") or "book", "title": args.get("title")}, uid)
    if name == "unsure_books":
        rows = search.unsure_books()
        who = library.requested_by([r["book_id"] for r in rows])
        return [{**r, "wished_by": who.get(r["book_id"], [])} for r in rows]
    if name == "book_hits":
        out = _stored(int(args["book_id"]))
        hits = [{**{k: r[k] for k in HIT_FIELDS if r.get(k) is not None}, "size_mb": round((r.get("size") or 0) / 1e6) or None,
                 "reasons": [f"{x['points']:+} {x['text']}" for x in r.get("reasons") or []]} for r in out["results"][:40]]
        return {"book": out["book"], "searched_at": out["searched_at"], "listed": out["listed"], "hits": hits}
    if name == "pick_history":
        if args.get("declined"):
            return declined_history(args.get("limit") or 50, args.get("offset") or 0)
        return history(args.get("scope") or "unsure", args.get("outcome") or "any", bool(args.get("include_failed")),
                       args.get("limit") or 50, args.get("offset") or 0)
    if name == "pick_hit":
        return _pick(int(args["book_id"]), args["guid"], user)
    if name == "decline_hits":
        return _decline(int(args["book_id"]), args.get("guids"))
    if name == "hide_hit":
        bid, guid = int(args["book_id"]), args["guid"]
        if args.get("undo"):
            search.unhide(bid, guid)
            return {"hidden": False}
        _hit(_stored(bid), guid)
        return {"hidden_until": search.hide(bid, guid)}
    raise LookupError(f"Unbekanntes Werkzeug: {name}")


def _ok(rid, result) -> dict:
    return {"jsonrpc": "2.0", "id": rid, "result": result}


def _err(rid, code: int, text: str) -> dict:
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": text}}


INSTRUCTIONS = ("Hörbuch-Bibliothek AudioBook Wizarrd: Serien, fehlende und angekündigte Bände, Meldungen. "
                "Unter «Treffer wählen» (unsure_books, book_hits) stehen Bände mit nur unsicheren Suchtreffern: "
                "Titel, Grösse und Laufzeit gegen den gesuchten Band prüfen, dann pick_hit, decline_hits oder hide_hit. "
                "pick_history zeigt frühere Entscheidungen mit dem Ergebnis der Prüfung.")


def handle(msg: dict, user: dict, load, calendar, to: str = "de") -> dict | None:
    """Eine JSON-RPC-Nachricht. Benachrichtigungen (ohne id) bekommen keine Antwort. to: Sprache der Texte."""
    method, rid, params = msg.get("method"), msg.get("id"), msg.get("params") or {}
    if rid is None:
        return None
    if method == "initialize":
        return _ok(rid, {"protocolVersion": params.get("protocolVersion") or PROTOCOL, "capabilities": {"tools": {"listChanged": False}},
                         "serverInfo": {"name": "audiobook-wizarrd", "version": __version__},
                         "instructions": i18n.tr(INSTRUCTIONS, to)})
    if method == "ping":
        return _ok(rid, {})
    if method == "tools/list":
        return _ok(rid, {"tools": tool_list(user, to)})
    if method == "tools/call":
        name = params.get("name")
        if not allowed(name, user):
            return _err(rid, -32602, i18n.tr(f"Unbekanntes Werkzeug: {name}", to))
        try:
            data = call(name, params.get("arguments") or {}, user, load, calendar)
            return _ok(rid, {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False, default=str)}], "isError": False})
        except KeyError as exc:  # Pflichtangabe fehlt
            return _ok(rid, {"content": [{"type": "text", "text": i18n.tr(f"Angabe fehlt: {exc.args[0]}", to)}], "isError": True})
        except Exception as exc:  # noqa: BLE001 - Fehler gehen als Werkzeug-Ergebnis an das Modell
            return _ok(rid, {"content": [{"type": "text", "text": i18n.tr(str(exc), to)[:500]}], "isError": True})
    return _err(rid, -32601, i18n.tr(f"Methode nicht unterstützt: {method}", to))
