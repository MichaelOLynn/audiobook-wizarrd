"""Anmeldung: ohne Passwort offen, mit Passwort ist jede Schnittstelle ausser /api/auth/ gesperrt."""
import os

os.environ["ABW_NO_TASKS"] = "1"

import pytest
from fastapi.testclient import TestClient

from abw import auth, config, db
from abw.api import app


@pytest.fixture
def client():
    db.init()
    c = db.conn()
    c.execute("DELETE FROM user")
    c.execute("DELETE FROM session")
    auth._fails.clear()
    with TestClient(app) as tc:
        yield tc
    c.execute("DELETE FROM user")
    c.execute("DELETE FROM session")


def test_ohne_passwort_ist_abw_offen(client):
    assert client.get("/api/auth/state").json() == {"enabled": False, "authenticated": True, "user": None, "role": "admin", "id": 1, "langs": ["en", "de"],
                                                 "content_langs": config.content_view(), "features": {k: True for k in db.FEATURES}, "date_format": "auto", "time_format": "auto", "player_settings": None,
                                                 "audible_sites": {"en": "audible.com", "de": "audible.de", "fr": "audible.fr", "nl": "audible.de"}}
    assert client.get("/api/review/count").status_code == 200


def test_ohne_passwort_von_aussen_gesperrt(client):
    for headers in ({"X-Forwarded-For": "203.0.113.5"}, {"Host": "abw.example.org"}, {"X-Real-IP": "203.0.113.5", "Host": "192.168.0.10:8790"}):
        assert client.get("/api/review/count", headers=headers).status_code == 403
        assert client.post("/api/auth/password", json={"user": "x", "password": "angreifer passwort"}, headers=headers).status_code == 403
        assert "Passwort" in client.get("/api/auth/state", headers=headers).json()["detail"]
    for host in ("192.168.0.10:8790", "server:8790", "localhost:8790", "server.tail1234.ts.net:8790"):
        assert client.get("/api/review/count", headers={"Host": host}).status_code == 200
    client.post("/api/auth/password", json={"user": "max", "password": "ein langes passwort"})
    assert client.get("/api/review/count", headers={"X-Forwarded-For": "203.0.113.5", "Host": "abw.example.org"}).status_code == 200


def test_mit_passwort_gesperrt_bis_zur_anmeldung(client):
    assert client.post("/api/auth/password", json={"user": "max", "password": "kurz"}).status_code == 400
    assert client.post("/api/auth/password", json={"user": "max", "password": "ein langes passwort"}).status_code == 200
    assert client.get("/api/review/count").status_code == 200  # nach dem Festlegen gleich angemeldet
    stored = auth.find("max")["hash"]
    assert "ein langes passwort" not in stored and "$" in stored
    client.cookies.clear()
    assert client.get("/api/review/count").status_code == 401
    assert client.get("/api/cover/x").status_code == 401
    assert client.get("/api/settings").status_code == 401
    assert client.get("/api/auth/state").json() == {"enabled": True, "authenticated": False, "user": None, "role": None, "id": None, "langs": ["en", "de"], "content_langs": config.content_view()}
    assert client.post("/api/auth/login", json={"user": "max", "password": "falsch falsch"}).status_code == 401
    assert client.post("/api/auth/login", json={"user": "Max", "password": "ein langes passwort"}).status_code == 200
    assert client.get("/api/review/count").status_code == 200
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/review/count").status_code == 401


def test_passwort_aendern_und_abschalten_nur_mit_bisherigem_passwort(client):
    client.post("/api/auth/password", json={"user": "max", "password": "ein langes passwort"})
    assert client.post("/api/auth/password", json={"user": "max", "password": "noch ein langes", "current": "falsch"}).status_code == 403
    assert client.post("/api/auth/disable", json={"current": "falsch"}).status_code == 403
    fremd = TestClient(app)  # nicht angemeldet: darf weder ändern noch abschalten
    assert fremd.post("/api/auth/password", json={"user": "x", "password": "angreifer passwort", "current": "ein langes passwort"}).status_code == 401
    assert fremd.post("/api/auth/disable", json={"current": "ein langes passwort"}).status_code == 403
    assert client.post("/api/auth/password", json={"user": "max", "password": "noch ein langes", "current": "ein langes passwort"}).status_code == 200
    assert client.post("/api/auth/disable", json={"current": "noch ein langes"}).status_code == 200
    assert not auth.enabled() and client.get("/api/review/count").status_code == 200


def test_sperre_nach_fuenf_fehlversuchen(client):
    client.post("/api/auth/password", json={"user": "max", "password": "ein langes passwort"})
    client.cookies.clear()
    for _ in range(5):
        assert client.post("/api/auth/login", json={"user": "max", "password": "falsch falsch"}).status_code == 401
    assert client.post("/api/auth/login", json={"user": "max", "password": "ein langes passwort"}).status_code == 429


def test_praeparierter_host_umgeht_die_anmeldung_nicht(client):
    """Starlette baut den Host in request.url ein; ein Host wie «x/api/auth/x?» darf den geprüften Pfad nicht verfälschen."""
    client.post("/api/auth/password", json={"user": "max", "password": "ein langes passwort"})
    client.cookies.clear()
    assert client.get("/api/settings").status_code == 401
    for host in ("x/api/auth/x?", "x/api/invite/x#", "a@b", "x/api/calendar.ics?"):
        assert client.get("/api/settings", headers={"Host": host}).status_code in (400, 401)
    assert client.get("/api/settings", headers={"Host": "x/api/auth/x?"}).status_code == 400


def test_ohne_passwort_oeffentliche_gegenstelle_gesperrt(client):
    """Ein lokal wirkender Host reicht nicht, wenn die Verbindung von einer öffentlichen Adresse kommt."""
    with TestClient(app, client=("81.6.40.1", 40000)) as fremd:
        assert fremd.get("/api/review/count", headers={"Host": "localhost:8790"}).status_code == 403
    for ip in ("192.168.1.20", "10.0.0.3", "172.18.0.1", "100.101.102.103", "127.0.0.1", "::1", "fd7a:115c:a1e0::1"):
        with TestClient(app, client=(ip, 40000)) as nah:
            assert nah.get("/api/review/count", headers={"Host": "server:8790"}).status_code == 200, ip


def test_schluessel_geloeschter_benutzer_gehen_nicht_auf_neue_konten_ueber(client):
    client.post("/api/auth/password", json={"user": "max", "password": "ein langes passwort"})
    uid = auth.create("eva", "noch ein langes passwort", "admin")
    key = auth.create_api_key(uid, "assistent")
    assert client.get("/api/settings", headers={"X-Api-Key": key}).status_code == 200
    auth.delete(uid)
    assert db.conn().execute("SELECT COUNT(*) FROM user_token WHERE user_id=?", (uid,)).fetchone()[0] == 0
    neu = auth.create("tom", "drittes langes passwort", "admin")
    assert neu > uid  # Nummer wird nicht wieder vergeben
    assert client.get("/api/settings", headers={"X-Api-Key": key}).status_code == 401


def test_verwaiste_schluessel_beim_start_entfernt(client):
    client.post("/api/auth/password", json={"user": "max", "password": "ein langes passwort"})
    c = db.conn()
    c.execute("INSERT INTO user_token(user_id, kind, token_hash, created) VALUES(99, 'api', 'verwaist', '2026-01-01')")
    db.init()
    assert c.execute("SELECT COUNT(*) FROM user_token WHERE token_hash='verwaist'").fetchone()[0] == 0
