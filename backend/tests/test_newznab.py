"""Usenet-Indexer direkt über Newznab, ohne Prowlarr (GitHub #25)."""
import json

import pytest
from fastapi.testclient import TestClient

from abw import api, config, db, newznab, usenet

FEED = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:newznab="http://www.newznab.com/DTD/2010/feeds/attributes/">
<channel>
<item>
  <title>Joe Abercrombie - Half a King (Unabridged) M4B</title>
  <guid isPermaLink="false">abc123</guid>
  <link>https://indexer.example/getnzb/abc123.nzb&amp;i=1&amp;r=KEY</link>
  <comments>https://indexer.example/details/abc123</comments>
  <pubDate>Mon, 01 Dec 2025 10:00:00 +0000</pubDate>
  <enclosure url="https://indexer.example/getnzb/abc123.nzb&amp;i=1&amp;r=KEY" length="312000000" type="application/x-nzb"/>
  <newznab:attr name="category" value="3030"/>
  <newznab:attr name="size" value="312000000"/>
  <newznab:attr name="grabs" value="42"/>
</item>
</channel>
</rss>"""

IX = {"name": "Geek", "url": "https://indexer.example", "key": "KEY", "cats": []}


class _Resp:
    def __init__(self, content=b"", status=200, headers=None):
        self.content, self.status_code, self.headers, self.next_request = content, status, headers or {}, None

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)
        return self


def test_liste_lesen_und_ohne_schluessel_ausliefern():
    text = json.dumps([{"name": "", "url": "https://api.nzbgeek.info/", "key": "K", "cats": "3030, 3050"}, {"name": "leer"}])
    rows = newznab.parse(text)
    assert rows == [{"name": "api.nzbgeek.info", "url": "https://api.nzbgeek.info", "key": "K", "cats": [3030, 3050]}]
    shown = json.loads(newznab.masked(text))
    assert shown == [{"name": "api.nzbgeek.info", "url": "https://api.nzbgeek.info", "key": "", "key_set": True, "cats": "3030,3050"}]
    assert newznab.masked("") == ""


def test_leerer_schluessel_behaelt_den_gespeicherten():
    stored = json.dumps([{"name": "A", "url": "https://a.example", "key": "ALT"}])
    sent = json.dumps([{"name": "A", "url": "https://a.example/", "key": ""}, {"name": "B", "url": "https://b.example", "key": ""}])
    merged = json.loads(newznab.with_keys(sent, stored))
    assert merged[0]["key"] == "ALT" and merged[1]["key"] == ""
    assert newznab.problem(json.dumps(merged)) == "Jeder Newznab-Indexer braucht einen API-Schlüssel"
    assert newznab.problem(json.dumps([{"url": "a.example", "key": "K"}])).startswith("Jeder Newznab-Indexer braucht eine Adresse")
    assert newznab.problem(json.dumps([{"url": "https://a.example", "key": "K", "cats": "3030;x"}])).startswith("Kategorien")
    assert newznab.problem(json.dumps([{"url": "https://a.example", "key": "K", "cats": "3030, 3050"}])) is None


def test_einstellungen_speichern_ohne_schluessel_zu_zeigen():
    db.init()
    client = TestClient(api.app)
    try:
        r = client.put("/api/config", json={"values": {"NEWZNAB_INDEXERS": json.dumps([{"name": "Geek", "url": "https://indexer.example", "key": "GEHEIM", "cats": ""}])}})
        assert r.status_code == 200
        assert "GEHEIM" not in r.text and json.loads(r.json()["fields"]["NEWZNAB_INDEXERS"]["value"])[0]["key_set"]
        # Oberfläche schickt den Schlüssel leer zurück, ändert nur den Namen
        r = client.put("/api/config", json={"values": {"NEWZNAB_INDEXERS": json.dumps([{"name": "NZBgeek", "url": "https://indexer.example", "key": "", "cats": ""}])}})
        assert r.status_code == 200
        assert config.NEWZNAB_INDEXERS == [{"name": "NZBgeek", "url": "https://indexer.example", "key": "GEHEIM", "cats": []}]
        assert usenet.configured()
        bad = client.put("/api/config", json={"values": {"NEWZNAB_INDEXERS": json.dumps([{"name": "X", "url": "https://neu.example", "key": ""}])}})
        assert bad.status_code == 400
    finally:
        config.save(db.conn(), {"NEWZNAB_INDEXERS": None})


def test_suche_liest_den_feed(monkeypatch):
    seen = {}

    def get(url, params=None, headers=None, timeout=None):
        seen.update(url=url, params=params)
        return _Resp(FEED)
    monkeypatch.setattr(newznab.httpx, "get", get)
    rows = newznab.search({**IX, "url": "https://indexer.example/api"}, "Half a King", [3030, 3050])
    assert seen["url"] == "https://indexer.example/api" and seen["params"]["cat"] == "3030,3050" and seen["params"]["apikey"] == "KEY"
    assert len(rows) == 1
    r = rows[0]
    assert r["guid"] == "abc123" and r["indexer"] == "Geek" and r["size"] == 312000000 and r["grabs"] == 42
    assert r["downloadUrl"].startswith("https://indexer.example/getnzb/") and r["infoUrl"].endswith("/details/abc123") and r["age"] > 0


def test_fehler_des_indexers_wird_gemeldet(monkeypatch):
    monkeypatch.setattr(newznab.httpx, "get", lambda *a, **k: _Resp(b'<error code="100" description="Incorrect user credentials"/>'))
    with pytest.raises(ValueError, match="Incorrect user credentials"):
        newznab.search(IX, "x", [3030])
    assert newznab.check([IX]) == {"ok": False, "text": "Geek: Incorrect user credentials"}
    monkeypatch.setattr(newznab.httpx, "get", lambda *a, **k: _Resp(FEED))
    assert newznab.check([IX])["ok"]


def test_usenet_suche_ohne_prowlarr(monkeypatch):
    monkeypatch.setattr(config, "USENET_INDEXER_IDS", [])
    monkeypatch.setattr(config, "NEWZNAB_INDEXERS", [{**IX, "cats": [3035]}])
    asked = []
    monkeypatch.setattr(newznab.httpx, "get", lambda url, params=None, **k: asked.append(params["cat"]) or _Resp(FEED))
    assert usenet.configured() and usenet.paused() == []
    found, errors = usenet.search({"title": "Half a King", "author": "Joe Abercrombie", "series": "Shattered Sea", "sequence": "1", "subtitle": ""})
    assert errors == [] and [h["guid"] for h in found] == ["abc123"] and found[0]["indexer"] == "Geek"
    assert set(asked) == {"3035"}  # eigene Kategorien des Indexers
    asked.clear()
    usenet.find("Half a King", [7020], audio=False)
    assert asked == ["7020"]  # E-Books immer in 7020


def test_nzb_kommt_direkt_vom_indexer(monkeypatch):
    monkeypatch.setattr(config, "USENET_INDEXER_IDS", [])
    monkeypatch.setattr(config, "NEWZNAB_INDEXERS", [IX])
    monkeypatch.setattr(newznab.httpx, "get", lambda *a, **k: _Resp(FEED))
    usenet.find("Half a King", [3030])
    calls = []

    class _Client:
        def __init__(self, **kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get(self, url, headers=None):
            calls.append((url, headers))
            return _Resp(b'<?xml version="1.0"?><nzb xmlns="http://www.newzbin.com/DTD/2003/nzb"><file subject="a"/></nzb>')
    monkeypatch.setattr(usenet.httpx, "Client", _Client)
    assert usenet.fetch_nzb("abc123").startswith(b"<?xml")
    url, headers = calls[0]
    assert url.startswith("https://indexer.example/getnzb/") and "X-Api-Key" not in headers
