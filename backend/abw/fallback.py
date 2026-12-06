"""Weitere Kataloge für Bände, die Audible nicht führt. Manche Verlage verkaufen neue Bände nur im eigenen Shop, manche
Serien fehlen bei Audible ganz. Nach dem Audible-Abgleich fragt ABW je Fassung:
- Audiobook Guild (Shop-Katalog, nur Englisch, ohne Schlüssel): Hörbücher mit Bandnummer und Erscheinungsdatum
- AudioSilo Meta (offener Katalog, ohne Schlüssel): Serien mit Bänden und Termin, auch Deutsch und Französisch
- Hardcover (eigener API-Schlüssel, nur Englisch): Bücher der Serie; ohne Hörbuch zeigt ein Band nur an, dass einer kommt
Neue Bände kommen als fehlend mit book.src. Der Audible-Abgleich löscht sie nicht; führt Audible den Band später, übernimmt
er den Eintrag. Mit Audible-Serie zählen nur Bände nach dem letzten Audible-Band (Lücken davor sind meist gewollt:
andere Fassung, Sammelband), ohne Audible-Serie alle fehlenden Bände."""
import re
import time
from datetime import date, datetime, timedelta, timezone

import httpx

from . import abs as abs_mod
from . import config, db

GUILD_URL = "https://audiobookguild.com"
AUDIOSILO_URL = "https://meta.audiosilo.app/api/v1"
HARDCOVER_URL = "https://api.hardcover.app/v1/graphql"
OPEN_DATE = "2100-01-01"  # Hörbuch angekündigt, Termin offen
NAMES = {"guild": "Audiobook Guild", "audiosilo": "AudioSilo", "hardcover": "Hardcover"}
RANK = {"guild": 0, "audiosilo": 1, "hardcover": 2}  # gleicher Band aus mehreren Quellen: die vordere gilt
MAX_AGE_DAYS = 7
PER_RUN = 150
_http = httpx.Client(timeout=40, headers={"User-Agent": "audiobook-wizarrd"})


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def enabled() -> list[str]:
    out = []
    if config.FALLBACK_GUILD:
        out.append("guild")
    if config.FALLBACK_AUDIOSILO:
        out.append("audiosilo")
    if hardcover_token():
        out.append("hardcover")
    return out


def hardcover_token() -> str:
    tok = config.secret("HARDCOVER_TOKEN").strip()
    return tok[7:].strip() if tok.lower().startswith("bearer ") else tok


# ---------- Audiobook Guild ----------

def _guild_seq(p: dict) -> float | None:
    """Bandnummer aus der Artikelnummer («VikingRuneSmith-b06-Audio»); Sammelboxen heissen «…-BOX01-…» und fallen weg."""
    for v in p.get("variants") or []:
        m = re.search(r"[-_]b(\d+)", v.get("sku") or "", re.I)
        if m:
            return float(m.group(1))
    return None


def _polite(url: str, **params) -> httpx.Response:
    """Shop-Abfrage mit Pause; bei «zu viele Anfragen» warten, wie lange der Shop es verlangt."""
    for attempt in range(4):
        time.sleep(2)
        r = _http.get(url, params=params)
        if r.status_code != 429:
            r.raise_for_status()
            return r
        wait = r.headers.get("retry-after", "")
        time.sleep(min(float(wait) if wait.replace(".", "", 1).isdigit() else 30 * (attempt + 1), 120))
    r.raise_for_status()
    return r


def _guild_fetch() -> list[dict]:
    out = []
    for page in range(1, 40):
        r = _polite(f"{GUILD_URL}/products.json", limit=250, page=page)
        prods = r.json().get("products") or []
        for p in prods:
            title = p.get("title") or ""
            if re.search(r"box\s*set|\bbooks?\s+\d+\s*[-–]\s*\d+|omnibus|bundle", title, re.I):
                continue  # Sammelbände
            if not any("audio" in f"{v.get('title')} {v.get('sku')}".lower() for v in p.get("variants") or []):
                continue  # Gutscheine, Werbung
            seq = _guild_seq(p)
            if seq is None or not p.get("product_type"):
                continue
            narr = [t[9:].strip() for t in p.get("tags") or [] if t.startswith("Narrator_")]
            out.append({"series": p["product_type"], "author": p.get("vendor") or "", "seq": seq, "title": title,
                        "release_date": (p.get("published_at") or "")[:10] or None,
                        "cover_url": ((p.get("images") or [{}])[0]).get("src"), "narrator": ", ".join(narr) or None,
                        "url": f"{GUILD_URL}/products/{p['handle']}" if p.get("handle") else None})
        if len(prods) < 250:
            break
    return out


_GUILD_DOWN = {"until": 0.0}


def guild(ed: dict, authors: set[str]) -> list[dict]:
    if ed["lang"] != "en":
        return []
    from .audible import _cached
    if time.time() < _GUILD_DOWN["until"]:
        raise RuntimeError("Audiobook Guild drosselt gerade")
    try:
        cat = _cached("guild:catalog", 24, _guild_fetch)  # einmal pro Tag (vier Seiten); der Shop drosselt schnell
    except Exception:
        _GUILD_DOWN["until"] = time.time() + 3600  # nicht bei jeder Serie erneut warten
        raise
    key = db.series_key(ed["name"])
    return [v for v in cat if db.series_key(v["series"]) == key and db.norm(v["author"]) in authors]


# ---------- AudioSilo ----------

def _silo(path: str, **params) -> dict:
    time.sleep(0.3)
    r = _http.get(AUDIOSILO_URL + path, params=params)
    if r.status_code == 404:
        return {}
    r.raise_for_status()
    return r.json()


def audiosilo(ed: dict, authors: set[str]) -> list[dict]:
    """Nur für Serien, die Audible nicht kennt: der Katalog stammt grossteils von Audible, darüber hinaus führt er bei
    Audible-Serien vor allem andere Fassungen, Novellen und Bände ohne Termin."""
    if ed["audible_asin"]:
        return []
    key = db.series_key(ed["name"])
    out = []
    for s in _silo("/series/search", q=ed["name"]).get("results") or []:
        if s.get("kind") != "series" or s.get("language") != ed["lang"] or db.series_key(s.get("name")) != key:
            continue
        d = _silo(f"/series/{s['id']}", limit=500)
        works = d.get("works") or []
        if not any(db.norm(a.get("name")) in authors for w in works for a in (w.get("work") or {}).get("authors") or []):
            continue  # gleichnamige Serie eines anderen Autors
        for w in works:
            seq = db.parse_seq(w.get("position"))
            work = w.get("work") or {}
            if seq is None or not work.get("title") or not work.get("release_date"):
                continue  # ohne Termin oft nur geplant
            out.append({"seq": seq, "title": work["title"], "release_date": work.get("release_date"),
                        "cover_url": work.get("cover_url"), "narrator": None,
                        "author": ", ".join(a["name"] for a in work.get("authors") or [] if a.get("name")) or None, "url": None})
    return out


# ---------- Hardcover ----------

HC_RECENT_DAYS = 730  # Buch ohne Hörbuch zählt nur, wenn es höchstens zwei Jahre alt ist oder noch erscheint
HC_QUERY = """query($n: [String!]!) { series(where: {name: {_in: $n}}, limit: 5) { id name slug author { name }
  book_series(order_by: {position: asc}, limit: 200) { position book { title slug release_date compilation
    image { url } contributions { author { name } } default_audio_edition { release_date } } } } }"""


def _hc(query: str, variables: dict, token: str | None = None) -> dict:
    time.sleep(1.1)  # höchstens 60 Abfragen pro Minute
    r = _http.post(HARDCOVER_URL, json={"query": query, "variables": variables},
                   headers={"authorization": "Bearer " + (token or hardcover_token())})
    r.raise_for_status()
    d = r.json()
    if d.get("errors"):
        raise RuntimeError(d["errors"][0].get("message") or "Hardcover-Fehler")
    return d.get("data") or {}


def hardcover(ed: dict, authors: set[str]) -> list[dict]:
    if ed["lang"] != "en":
        return []
    key = db.series_key(ed["name"])
    recent = (date.today() - timedelta(days=HC_RECENT_DAYS)).isoformat()
    out = []
    # Der Server erlaubt keine unscharfe Suche (ilike): Name wie geführt und in Titelschreibweise
    for s in _hc(HC_QUERY, {"n": list(dict.fromkeys([ed["name"], ed["name"].title()]))}).get("series") or []:
        if db.series_key(s.get("name")) != key:
            continue
        rows = s.get("book_series") or []
        if db.norm((s.get("author") or {}).get("name")) not in authors and not any(
                db.norm(c["author"]["name"]) in authors for r in rows for c in (r.get("book") or {}).get("contributions") or [] if c.get("author")):
            continue
        for r in rows:
            b = r.get("book") or {}
            seq = r.get("position")
            if seq is None or b.get("compilation") or not b.get("title"):
                continue
            audio = (b.get("default_audio_edition") or {}).get("release_date")
            if not audio and (b.get("release_date") or "") < recent:
                continue  # altes Buch ohne Hörbuch: kommt kaum noch eines
            out.append({"seq": float(seq), "title": b["title"], "release_date": audio or OPEN_DATE, "src_date": b.get("release_date"),
                        "cover_url": (b.get("image") or {}).get("url"), "narrator": None,
                        "author": next((c["author"]["name"] for c in b.get("contributions") or [] if c.get("author")), None),
                        "url": f"https://hardcover.app/books/{b['slug']}" if b.get("slug") else None})
    return out


SOURCES = {"guild": guild, "audiosilo": audiosilo, "hardcover": hardcover}


def check(token: str) -> dict:
    """Verbindung prüfen (Einstellungen › Verbindungen): Audiobook Guild immer, Hardcover mit Schlüssel."""
    try:
        _polite(f"{GUILD_URL}/products.json", limit=1)
    except Exception as exc:  # noqa: BLE001 - Meldung für die Oberfläche
        return {"ok": False, "text": f"Audiobook Guild nicht erreichbar: {exc}"}
    tok = token.strip()
    if not tok:
        return {"ok": True, "text": "Audiobook Guild erreichbar, Hardcover ohne Schlüssel aus"}
    tok = tok[7:].strip() if tok.lower().startswith("bearer ") else tok
    try:
        _hc("query { me { username } }", {}, tok)
    except Exception as exc:  # noqa: BLE001 - Meldung für die Oberfläche
        return {"ok": False, "text": f"Hardcover lehnt den Schlüssel ab: {exc}"}
    return {"ok": True, "text": "Audiobook Guild und Hardcover erreichbar"}


# ---------- Abgleich ----------

FOREIGN = re.compile(r"[\u0370-\u03ff\u0400-\u04ff\u0590-\u06ff\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")  # andere Schrift: Originalausgabe
SKIP_TITLE = re.compile(r"dramati[sz]ed|adaptation|h[öo]rspiel|untitled|box\s*set|omnibus", re.I)


def _same_title(a: str, b: str, series: str) -> bool:
    """Gleicher Band? Ohne Seriennamen verglichen; einer im anderen enthalten oder fast gleich."""
    from difflib import SequenceMatcher
    s = db.norm(series)
    x, y = db.norm(a).replace(s, ""), db.norm(b).replace(s, "")
    if not x or not y:
        return db.norm(a) == db.norm(b)
    return x in y or y in x or SequenceMatcher(None, x, y).ratio() >= 0.75


def agrees(vols: list[dict], known: dict[float, str], series: str) -> bool:
    """Zählt die Quelle die Bände wie ABW? Bei bekannten Bänden müssen mindestens zwei Drittel der gemeinsamen
    Bandnummern denselben Titel tragen; ohne gemeinsame Nummer nur, wenn ABW selbst noch keinen Band kennt."""
    shared = [(known[v["seq"]], v["title"]) for v in vols if v["seq"] in known]
    if not shared:
        return not known
    return sum(_same_title(a, b, series) for a, b in shared) * 3 >= len(shared) * 2


def volumes(ed: dict, authors: set[str], sources: list[str], known: dict[float, str] | None = None) -> tuple[dict[float, dict], bool]:
    """Bände je Bandnummer aus allen Quellen (vordere Quelle gewinnt). ok=False, wenn eine Quelle nicht antwortete.
    Halbe Bandnummern (Novellen), Hörspielfassungen und Quellen mit anderer Zählung fallen weg."""
    found: dict[float, dict] = {}
    ok = True
    for src in sorted(sources, key=RANK.get):
        try:
            vols = SOURCES[src](ed, authors)
        except Exception:  # noqa: BLE001 - Quelle gerade nicht erreichbar: die anderen zählen trotzdem
            ok = False
            continue
        vols = [v for v in vols if v["seq"] == int(v["seq"]) and not SKIP_TITLE.search(v["title"]) and not FOREIGN.search(v["title"])]
        if known is not None and not agrees(vols, known, ed["name"]):
            continue
        for v in vols:
            if v["seq"] not in found:
                found[v["seq"]] = {**v, "src": src}
    return found, ok


def fill_edition(edition_id: int, sources: list[str] | None = None) -> int:
    """Fehlende Bände einer Fassung aus den weiteren Katalogen ergänzen; gibt die Zahl neuer Bände zurück."""
    c = db.conn()
    ed = c.execute("SELECT * FROM edition WHERE id=?", (edition_id,)).fetchone()
    sources = enabled() if sources is None else sources
    if not ed or not sources:
        return 0
    books = c.execute("SELECT * FROM book WHERE edition_id=?", (edition_id,)).fetchall()
    authors = {db.norm(abs_mod.primary_author(b["author"])) for b in books if b["author"]}
    authors |= {db.norm(abs_mod.primary_author(b["author"], resolve=False)) for b in books if b["author"]}
    authors.discard("")
    if not authors:
        c.execute("UPDATE edition SET fb_at=? WHERE id=?", (_now(), edition_id))
        return 0
    known = {b["seq"] for b in books if b["seq"] is not None and not b["src"]}
    found, _ = volumes(dict(ed), authors, sources, {b["seq"]: b["title"] for b in books if b["seq"] is not None and not b["src"]})
    mine = {b["seq"]: b for b in books if b["seq"] is not None and b["src"] and not b["owned"]}
    floor = max(known) if ed["audible_asin"] and known else None
    first = ed["fb_at"] is None
    today = date.today().isoformat()
    new = 0
    for seq, v in sorted(found.items()):
        if seq in known or (floor is not None and seq <= floor):
            continue
        vals = (v["title"], v.get("author"), v.get("narrator"), _fmt_seq(seq), seq, v.get("release_date"), v.get("cover_url"),
                v["src"], v.get("url"), v.get("src_date"))
        old = mine.get(seq)
        if old:
            c.execute("UPDATE book SET title=?, author=COALESCE(?, author), narrator=COALESCE(?, narrator), sequence=?, seq=?,"
                      " release_date=?, cover_url=COALESCE(?, cover_url), src=?, src_url=?, src_date=? WHERE id=?", (*vals, old["id"]))
            continue
        cur = c.execute("INSERT INTO book(edition_id, lang, title, author, narrator, sequence, seq, release_date, cover_url, owned,"
                        " src, src_url, src_date) VALUES(?,?,?,?,?,?,?,?,?,0,?,?,?)", (edition_id, ed["lang"], *vals))
        new += 1
        if not first:
            from . import notifications
            upcoming = (v.get("release_date") or "") > today
            when = "" if not upcoming else "Termin offen" if v["release_date"] >= "2100" else "erscheint am " + ".".join(reversed(v["release_date"].split("-")))
            notifications.book_event("announced" if upcoming else "new_book", "Neuer Band angekündigt" if upcoming else "Neues Hörbuch erschienen",
                                     {"id": cur.lastrowid, "edition_id": edition_id, "title": v["title"], "sequence": _fmt_seq(seq),
                                      "author": v.get("author"), "cover_url": v.get("cover_url")}, extra=when)
    # Band inzwischen bei Audible oder im Bestand: den Eintrag aus dem Katalog nicht doppelt führen
    for seq, b in mine.items():
        if seq in known and not b["wanted"] and not c.execute(
                "SELECT 1 FROM download WHERE book_id=? AND state IN ('queued','downloading','arrived','verified','review','imported')", (b["id"],)).fetchone():
            c.execute("DELETE FROM book WHERE id=?", (b["id"],))
    c.execute("UPDATE edition SET fb_at=? WHERE id=?", (_now(), edition_id))
    return new


def _fmt_seq(seq: float) -> str:
    return str(int(seq)) if seq == int(seq) else str(seq)


def sync(progress=lambda msg: None, max_age_days: float = MAX_AGE_DAYS) -> str:
    """Fassungen, die jemand verfolgt (Bestand, überwacht, hinzugefügt), einmal pro Woche abfragen."""
    sources = enabled()
    if not sources:
        return "Keine weiteren Kataloge eingeschaltet"
    c = db.conn()
    limit = (datetime.now(timezone.utc) - timedelta(days=max_age_days)).isoformat()
    ids = [r["id"] for r in c.execute(
        "SELECT e.id FROM edition e WHERE e.variant IS NULL AND COALESCE(e.kind, '')<>'single' AND e.lang IN (" + ",".join("?" * len(config.CONTENT_LANGS)) + ")"
        " AND (e.fb_at IS NULL OR e.fb_at < ?)"
        " AND (e.monitored=1 OR e.link_source='added' OR EXISTS (SELECT 1 FROM book b WHERE b.edition_id=e.id AND b.owned=1))"
        " ORDER BY e.fb_at IS NOT NULL, e.fb_at LIMIT ?", (*config.CONTENT_LANGS, limit, PER_RUN))]
    new = 0
    for i, eid in enumerate(ids, 1):
        try:
            new += fill_edition(eid, sources)
        except Exception:  # noqa: BLE001 - nächste Fassung
            continue
        if i % 10 == 0 or i == len(ids):
            progress(f"{i} von {len(ids)} Serien abgefragt")
    return f"{len(ids)} Serien abgefragt, {new} Bände ergänzt"
