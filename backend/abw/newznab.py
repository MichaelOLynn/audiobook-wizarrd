"""Usenet-Indexer direkt über die Newznab-Schnittstelle, ohne Prowlarr (NZBgeek, NZBFinder, DrunkenSlug usw.).

Eingetragen in der Einstellung NEWZNAB_INDEXERS als JSON-Liste [{"name", "url", "key", "cats"}]. cats ersetzt die
Kategorien der Hörbuchsuche für diesen Indexer (leer = wie bei Prowlarr); die E-Book-Suche nimmt immer 7020.
Treffer kommen im Format von Prowlarr zurück, damit Bewertung und NZB-Abruf dieselben bleiben.
"""
import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import httpx

from . import __version__

UA = f"AudioBookWizarrd/{__version__}"  # manche Indexer sperren Standard-Agenten mit 403
NS = "{http://www.newznab.com/DTD/2010/feeds/attributes/}"
TIMEOUT = 60


def parse(text: str) -> list[dict]:
    """Indexer aus dem gespeicherten JSON; Einträge ohne Adresse fallen weg."""
    try:
        rows = json.loads(text) if text and text.strip() else []
    except ValueError:
        return []
    out = []
    for r in rows if isinstance(rows, list) else []:
        if not isinstance(r, dict) or not str(r.get("url") or "").strip():
            continue
        url = str(r["url"]).strip().rstrip("/")
        out.append({"name": str(r.get("name") or "").strip() or re.sub(r"^https?://", "", url).split("/")[0],
                    "url": url, "key": str(r.get("key") or "").strip(), "cats": cats(r.get("cats"))})
    return out


def cats(value) -> list[int]:
    """Kategorien als Zahlenliste, aus «3030, 3050» oder [3030, 3050]."""
    items = value if isinstance(value, list) else str(value or "").split(",")
    return [int(x) for x in (str(i).strip() for i in items) if x.isdigit()]


def problem(text: str) -> str | None:
    """Prüft die Liste vor dem Speichern; None = in Ordnung."""
    try:
        rows = json.loads(text)
    except ValueError:
        return "Die Liste der Newznab-Indexer ist kein gültiges JSON"
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        return "Die Liste der Newznab-Indexer ist kein gültiges JSON"
    for r in rows:
        if not re.match(r"^https?://", str(r.get("url") or "").strip()):
            return "Jeder Newznab-Indexer braucht eine Adresse, die mit http:// oder https:// beginnt"
        if not str(r.get("key") or "").strip():
            return "Jeder Newznab-Indexer braucht einen API-Schlüssel"
        c = r.get("cats") or ""
        if not isinstance(c, list) and not re.fullmatch(r"[\d,\s]*", str(c)):
            return "Kategorien nur als Zahlen mit Komma, etwa 3030,3050"
    return None


def with_keys(text: str, stored: str) -> str:
    """Die Oberfläche bekommt die Schlüssel nie zu sehen und schickt sie leer zurück: dann gilt der gespeicherte Schlüssel
    des Indexers mit derselben Adresse."""
    try:
        rows = json.loads(text)
    except ValueError:
        return text
    if not isinstance(rows, list):
        return text
    keys = {x["url"]: x["key"] for x in parse(stored)}
    for r in rows:
        if isinstance(r, dict) and not str(r.get("key") or "").strip():
            r["key"] = keys.get(str(r.get("url") or "").strip().rstrip("/"), "")
    return json.dumps(rows)


def masked(text: str) -> str:
    """Für die Oberfläche: Schlüssel leer, dafür key_set."""
    return json.dumps([{"name": x["name"], "url": x["url"], "key": "", "key_set": bool(x["key"]),
                        "cats": ",".join(map(str, x["cats"]))} for x in parse(text)]) if parse(text) else ""


def _api(ix: dict) -> str:
    """Adresse der Schnittstelle: eingetragen mit oder ohne /api."""
    return ix["url"] if ix["url"].endswith("/api") else ix["url"] + "/api"


def _xml(data: bytes) -> ET.Element:
    if b"<!ENTITY" in data.upper():
        raise ValueError("Antwort des Indexers ungültig")
    root = ET.fromstring(re.sub(rb"<!DOCTYPE[^>]*>", b"", data, count=1))
    if root.tag == "error":  # <error code="100" description="Incorrect user credentials"/>
        raise ValueError(root.get("description") or f"Fehler {root.get('code')}")
    return root


def _age(pub: str | None) -> float | None:
    try:
        return max(0.0, (datetime.now(timezone.utc) - parsedate_to_datetime(pub)).total_seconds() / 86400) if pub else None
    except (TypeError, ValueError):
        return None


def search(ix: dict, query: str, categories: list[int]) -> list[dict]:
    """Ein Suchbegriff bei einem Indexer. Treffer wie bei Prowlarr (guid, title, size, age, grabs, infoUrl, downloadUrl)."""
    params = {"t": "search", "q": query, "cat": ",".join(map(str, categories)), "apikey": ix["key"], "extended": 1, "limit": 100}
    r = httpx.get(_api(ix), params=params, headers={"User-Agent": UA}, timeout=TIMEOUT)
    r.raise_for_status()
    out = []
    for it in _xml(r.content).iter("item"):
        attrs = {a.get("name"): a.get("value") for a in it.findall(NS + "attr")}
        enc = it.find("enclosure")
        link = (enc.get("url") if enc is not None else None) or it.findtext("link")
        guid = it.findtext("guid") or attrs.get("guid") or link
        if not link or not guid or not re.match(r"^https?://", link):
            continue
        size = attrs.get("size") or (enc.get("length") if enc is not None else None)
        out.append({"guid": guid, "title": it.findtext("title") or "", "indexer": ix["name"], "protocol": "usenet",
                    "size": int(size) if str(size or "").isdigit() else None, "age": _age(it.findtext("pubDate")),
                    "grabs": int(attrs["grabs"]) if str(attrs.get("grabs") or "").isdigit() else None,
                    "infoUrl": it.findtext("comments"), "downloadUrl": link, "newznab": ix["url"]})
    return out


def check(rows: list[dict]) -> dict:
    """Verbindungstest: jeder Indexer muss eine Suche mit seinem Schlüssel beantworten."""
    if not rows:
        return {"ok": False, "text": "Kein Newznab-Indexer eingetragen"}
    bad = []
    for ix in rows:
        try:
            if not ix["key"]:
                raise ValueError("Schlüssel fehlt")
            r = httpx.get(_api(ix), params={"t": "search", "cat": "3030", "limit": 1, "apikey": ix["key"]},
                          headers={"User-Agent": UA}, timeout=20)
            r.raise_for_status()
            _xml(r.content)
        except Exception as exc:  # noqa: BLE001
            bad.append(f"{ix['name']}: {exc if isinstance(exc, ValueError) else type(exc).__name__}")
    if bad:
        return {"ok": False, "text": "; ".join(bad)[:300]}
    return {"ok": True, "text": f"{len(rows)} Indexer erreichbar"}
