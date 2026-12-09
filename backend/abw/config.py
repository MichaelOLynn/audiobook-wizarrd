"""Einstellungen. Grundwerte kommen aus Umgebungsvariablen (.env), in der Oberfläche gespeicherte Werte aus der Datenbank
(Tabelle setting, Schlüssel «cfg:<NAME>») und gehen vor. reload() setzt die Modulwerte neu; aufgerufen beim Start und nach
jedem Speichern. Keine Zugangsdaten im Code.
"""
import os
from dataclasses import dataclass
from pathlib import Path

from . import langs

DATA_DIR = Path(os.environ.get("ABW_DATA_DIR", "./data"))
DB_PATH = DATA_DIR / "abw.db"
STATIC_DIR = Path(os.environ.get("ABW_STATIC_DIR", "../frontend/dist"))

# Sprachen der Hörbücher, in dieser Reihenfolge (Englisch zuerst: Original der meisten Übersetzungen); siehe langs.py
CONTENT_LANGS = langs.CODES
AUDIBLE_LANG = {x.code: x.audible for x in langs.LANGS}
# Name der Sprache in Meldungen (übersetzt wird beim Ausliefern, siehe i18n.py)
LANG_NAME = {x.code: x.name for x in langs.LANGS}
# Audible-Stores: Kürzel -> (Domäne, Provider in Audiobookshelf). ASINs gelten je Store; die Wahl sollte zum Match der
# Bibliothek in Audiobookshelf passen.
REGIONS = {"us": ("audible.com", "audible"), "uk": ("audible.co.uk", "audible.uk"), "ca": ("audible.ca", "audible.ca"),
           "au": ("audible.com.au", "audible.au"), "de": ("audible.de", "audible.de"), "fr": ("audible.fr", "audible.fr"),
           "it": ("audible.it", "audible.it"), "es": ("audible.es", "audible.es"), "in": ("audible.in", "audible.in"),
           "jp": ("audible.co.jp", "audible.jp")}


@dataclass(frozen=True)
class Field:
    env: str                # Umgebungsvariable mit dem Grundwert
    kind: str = "str"       # str, url, ids, keys, path, bool, float, secret, scheme, region, libs, newznab
    default: str = ""
    group: str = ""         # Abschnitt in den Einstellungen


FIELDS: dict[str, Field] = {
    "ABS_URL": Field("ABS_URL", "url", "http://localhost:13378", "abs"),
    "ABS_PUBLIC_URL": Field("ABS_PUBLIC_URL", "url", "", "abs"),
    "ABS_API_KEY": Field("ABS_API_KEY", "secret", "", "abs"),
    # je Sprache: Hauptbibliothek in Audiobookshelf und ihr Ordner
    **{f"ABS_LIBRARY_{x.code.upper()}": Field(f"ABS_LIBRARY_{x.code.upper()}", "str", "", "library") for x in langs.LANGS},
    **{f"LIBRARY_{x.code.upper()}_ROOT": Field(f"LIBRARY_{x.code.upper()}_ROOT", "path", f"/library-root/audiobooks-{x.code}", "library")
       for x in langs.LANGS},
    "LIBRARY_TRASH": Field("LIBRARY_TRASH", "path", "/library-root/.abw-trash", "library"),
    # Weitere Bibliotheken: JSON-Liste [{"id": "<ABS-ID>", "lang": "en", "root": "/library-root/litrpg"}]
    "ABS_LIBRARIES_MORE": Field("ABS_LIBRARIES_MORE", "libs", "", "library"),
    **{f"AUDIBLE_REGION_{x.code.upper()}": Field(f"AUDIBLE_REGION_{x.code.upper()}", "region", x.region, "library") for x in langs.LANGS},
    "IMPORT_ENABLED": Field("ABW_IMPORT_ENABLED", "bool", "0", "library"),
    "IMPORT_HARDLINK": Field("ABW_IMPORT_HARDLINK", "bool", "0", "library"),  # Hardlink statt Kopie, Rückfall auf Kopie
    # Ordnerstruktur beim Ablegen (siehe folders.py)
    "FOLDER_SERIES": Field("ABW_FOLDER_SERIES", "scheme", "{series}/<Book {seq} - >{title}", "folders"),
    "FOLDER_SINGLE": Field("ABW_FOLDER_SINGLE", "scheme", "Standalone - {author}/{title}", "folders"),
    "PROWLARR_URL": Field("PROWLARR_URL", "url", "", "prowlarr"),
    "PROWLARR_API_KEY": Field("PROWLARR_API_KEY", "secret", "", "prowlarr"),
    "USENET_INDEXER_IDS": Field("USENET_INDEXER_IDS", "ids", "", "prowlarr"),
    "TORRENT_INDEXER_IDS": Field("TORRENT_INDEXER_IDS", "ids", "", "prowlarr"),
    "EBOOK_TORRENT_INDEXER_IDS": Field("EBOOK_TORRENT_INDEXER_IDS", "ids", "", "prowlarr"),
    # Usenet-Indexer ohne Prowlarr: JSON-Liste [{"name", "url", "key", "cats"}] (newznab.py); enthält Schlüssel
    "NEWZNAB_INDEXERS": Field("ABW_NEWZNAB_INDEXERS", "newznab", "", "newznab"),
    "USENET_CLIENT": Field("ABW_USENET_CLIENT", "str", "sabnzbd", "sabnzbd"),  # sabnzbd oder nzbget
    "SAB_URL": Field("SABNZBD_URL", "url", "", "sabnzbd"),
    "SABNZBD_API_KEY": Field("SABNZBD_API_KEY", "secret", "", "sabnzbd"),
    "NZBGET_USERNAME": Field("NZBGET_USERNAME", "secret", "", "sabnzbd"),
    "NZBGET_PASSWORD": Field("NZBGET_PASSWORD", "secret", "", "sabnzbd"),
    "SAB_CATEGORY": Field("SABNZBD_CATEGORY", "str", "audiobooks", "sabnzbd"),
    "USENET_COMPLETE_ROOT": Field("USENET_COMPLETE_ROOT", "path", "/usenet-complete", "sabnzbd"),
    "TORRENT_CLIENT": Field("ABW_TORRENT_CLIENT", "str", "qbittorrent", "qbit"),  # qbittorrent, transmission, deluge, realdebrid, torbox
    "QBIT_URL": Field("QBIT_URL", "url", "", "qbit"),
    "QBIT_USERNAME": Field("QBIT_USERNAME", "secret", "", "qbit"),
    "QBIT_PASSWORD": Field("QBIT_PASSWORD", "secret", "", "qbit"),
    "QBIT_SAVE_ROOT": Field("QBIT_SAVE_ROOT", "path", "", "qbit"),
    "QBIT_CATEGORY": Field("QBIT_CATEGORY", "str", "abw", "qbit"),
    "DEBRID_API_KEY": Field("DEBRID_API_KEY", "secret", "", "qbit"),  # Real-Debrid oder TorBox
    "TORRENT_COMPLETE_ROOT": Field("TORRENT_COMPLETE_ROOT", "path", "/torrent-complete", "qbit"),
    # Fertige Torrents weiter verteilen (private Tracker); ABW lässt Torrent und Ordner dann dem Download-Programm
    "TORRENT_SEED": Field("ABW_TORRENT_SEED", "bool", "0", "qbit"),
    # Reihenfolge der Quellen beim Suchen, Kennungen mit Komma; fehlende kommen in der Grundreihenfolge dahinter
    "SOURCE_ORDER": Field("ABW_SOURCE_ORDER", "keys", "", "sources"),
    "NTFY_URL": Field("NTFY_URL", "url", "", "notify"),
    "NTFY_TOPIC": Field("NTFY_TOPIC", "str", "", "notify"),
    "NTFY_TOKEN": Field("NTFY_TOKEN", "secret", "", "notify"),
    "WEBHOOK_URL": Field("ABW_WEBHOOK_URL", "secret", "", "notify"),  # Discord, Slack, Teams oder eigener Empfänger (JSON)
    "PUBLIC_URL": Field("ABW_PUBLIC_URL", "url", "", "notify"),
    # Weitere Kataloge für Bände, die Audible nicht führt (fallback.py); Hardcover nur mit eigenem Schlüssel
    "FALLBACK_GUILD": Field("ABW_FALLBACK_GUILD", "bool", "1", "catalogs"),
    "FALLBACK_AUDIOSILO": Field("ABW_FALLBACK_AUDIOSILO", "bool", "1", "catalogs"),
    "HARDCOVER_TOKEN": Field("HARDCOVER_TOKEN", "secret", "", "catalogs"),
    "FLARESOLVERR_URL": Field("FLARESOLVERR_URL", "url", "", "extra"),  # optional: Goodreads und Erweiterungen
    "AUDIBLE_DELAY": Field("AUDIBLE_DELAY", "float", "0.35", "extra"),
    "WHISPER_MODEL": Field("WHISPER_MODEL", "str", "small", "extra"),
    "WHISPER_CACHE": Field("WHISPER_CACHE", "path", "", "extra"),  # Ordner mit schon geladenem Modell
    "IMPORT_ROOT": Field("ABW_IMPORT_ROOT", "path", "/import", "extra"),  # Eingangsordner für den Handimport (nur lesend)
}
# Bibliotheksordner je Sprache (darin legt ABW ab; Schreibrecht nötig)
LIBRARY_ROOT_FIELDS = tuple(f"LIBRARY_{lang.upper()}_ROOT" for lang in CONTENT_LANGS)
PREFIX = "cfg:"
_stored: dict[str, str] = {}  # in der Datenbank gespeicherte Werte


def _env(f: Field) -> str:
    if f.kind == "secret":
        path = os.environ.get(f.env + "_FILE", "")
        if path and Path(path).is_file():
            return Path(path).read_text().strip()
        return os.environ.get(f.env, "")
    if f.kind == "region":  # Compose setzt leere Variablen; dann gilt der Grundwert, auch in der Anzeige
        return os.environ.get(f.env) or f.default
    return os.environ.get(f.env, f.default)


def raw(name: str) -> str:
    """Wert als Text: gespeichert vor Umgebung vor Grundwert."""
    f = FIELDS[name]
    return _stored[name] if name in _stored else _env(f)


def source(name: str) -> str:
    """Woher der Wert kommt: «db», «env» oder «default»."""
    f = FIELDS[name]
    if name in _stored:
        return "db"
    # Leere Variablen setzt Compose für jedes nicht ausgefüllte Feld: sie zählen nicht als «aus .env»
    if (f.kind == "secret" and _env(f)) or os.environ.get(f.env):
        return "env"
    return "default"


def _typed(name: str, text: str):
    kind = FIELDS[name].kind
    if kind == "url":
        return text.strip().rstrip("/")
    if kind == "ids":
        return [int(x) for x in text.split(",") if x.strip().isdigit()]
    if kind == "keys":
        return list(dict.fromkeys(x.strip().lower() for x in text.split(",") if x.strip()))
    if kind == "path":
        return Path(text) if text.strip() else None
    if kind == "bool":
        return text.strip().lower() in ("1", "true", "ja", "yes", "on")
    if kind == "scheme":  # ungültiges Schema (etwa von Hand in .env): Grundschema, damit die Ablage nicht scheitert
        from . import folders
        return text.strip() if not folders.problem(text, single=name == "FOLDER_SINGLE") else FIELDS[name].default
    if kind == "region":
        return text.strip().lower() if text.strip().lower() in REGIONS else FIELDS[name].default
    if kind == "libs":
        return parse_libs(text)
    if kind == "newznab":
        from . import newznab
        return newznab.parse(text)
    if kind == "float":
        try:
            return float(text)
        except ValueError:
            return float(FIELDS[name].default)
    return text.strip()


def parse_libs(text: str) -> list[dict]:
    """Weitere Bibliotheken aus dem gespeicherten JSON; unvollständige Einträge fallen weg."""
    import json
    try:
        rows = json.loads(text) if text.strip() else []
    except ValueError:
        return []
    return [{"id": str(r["id"]).strip(), "lang": r["lang"], "root": str(r.get("root") or "").strip(),
             "trash": str(r.get("trash") or "").strip() if trash_ok(r) else ""}
            for r in rows if isinstance(r, dict) and str(r.get("id") or "").strip() and r.get("lang") in AUDIBLE_LANG]


def trash_ok(row: dict) -> bool:
    """Taugt der eigene Papierkorb einer weiteren Bibliothek? Leer = automatisch. Innerhalb der Bibliothek braucht er einen
    Ordner mit Punkt am Anfang, sonst liest Audiobookshelf ihn als Bücher ein."""
    text, root = str(row.get("trash") or "").strip(), str(row.get("root") or "").strip()
    if not text:
        return True
    trash = Path(os.path.normpath(text))
    if not trash.is_absolute() or trash == Path("/"):
        return False
    base = Path(os.path.normpath(root)) if root else None
    return not (base and trash.is_relative_to(base)) or any(x.startswith(".") for x in trash.relative_to(base).parts)


def libs_ok(text: str) -> bool:
    """Prüft die Liste der weiteren Bibliotheken vor dem Speichern."""
    import json
    try:
        rows = json.loads(text)
    except ValueError:
        return False
    return isinstance(rows, list) and all(
        isinstance(r, dict) and str(r.get("id") or "").strip() and r.get("lang") in AUDIBLE_LANG
        and str(r.get("root") or "").startswith("/") for r in rows)


def reload(conn=None) -> None:
    """Gespeicherte Werte aus der Datenbank lesen und alle Modulwerte neu setzen."""
    _stored.clear()
    if conn is not None:
        try:
            for r in conn.execute("SELECT key, value FROM setting WHERE key LIKE ?", (PREFIX + "%",)):
                name = r[0][len(PREFIX):]
                if name in FIELDS:
                    _stored[name] = r[1]
        except Exception:  # noqa: BLE001 - Tabelle fehlt noch: dann nur Umgebung
            pass
    g = globals()
    for name, f in FIELDS.items():
        if f.kind != "secret":
            g[name] = _typed(name, raw(name))
    # Pfade ohne Wert behalten ihren Grundwert, damit Path-Rechnungen nicht an None scheitern
    for name in (*LIBRARY_ROOT_FIELDS, "LIBRARY_TRASH", "USENET_COMPLETE_ROOT", "TORRENT_COMPLETE_ROOT"):
        if g[name] is None:
            g[name] = Path(FIELDS[name].default)
    g["QBIT_SAVE_ROOT"] = str(g["QBIT_SAVE_ROOT"] or "").rstrip("/")
    g["WHISPER_CACHE"] = str(g["WHISPER_CACHE"] or "")
    g["ABS_LIBRARIES"] = {lang: g[f"ABS_LIBRARY_{lang.upper()}"] for lang in CONTENT_LANGS}  # Sprache -> Hauptbibliothek
    g["LIBRARY_ROOT"] = {lang: g[f"LIBRARY_{lang.upper()}_ROOT"] for lang in CONTENT_LANGS}
    # Alle Bibliotheken, je Sprache die Hauptbibliothek zuerst: ID -> {id, lang, root, main}
    libs = {lib: {"id": lib, "lang": lang, "root": g["LIBRARY_ROOT"][lang], "main": True} for lang, lib in g["ABS_LIBRARIES"].items() if lib}
    for r in g["ABS_LIBRARIES_MORE"]:
        if r["id"] not in libs:
            libs[r["id"]] = {"id": r["id"], "lang": r["lang"], "root": Path(r["root"]) if r["root"] else None, "main": False,
                             "trash": Path(r["trash"]) if r["trash"] else None}
    g["LIBS"] = libs
    region = {lang: g[f"AUDIBLE_REGION_{lang.upper()}"] for lang in CONTENT_LANGS}
    g["AUDIBLE_SITE"] = {lang: REGIONS[r][0] for lang, r in region.items()}  # für Links auf die Audible-Seite
    g["MARKETPLACE"] = {lang: f"https://api.{REGIONS[r][0]}" for lang, r in region.items()}
    g["ABS_PROVIDER"] = {lang: REGIONS[r][1] for lang, r in region.items()}
    # Sprachen in Gebrauch: die mit einer Bibliothek. Ohne jede Bibliothek (frische Installation) Englisch und Deutsch,
    # damit Entdecken und Suche im Audible-Katalog schon gehen.
    g["LANGS"] = [lang for lang in CONTENT_LANGS if any(x["lang"] == lang for x in libs.values())] or ["en", "de"]


def main_lib(lang: str) -> str | None:
    """Hauptbibliothek einer Sprache; ohne sie die erste weitere Bibliothek dieser Sprache."""
    return ABS_LIBRARIES.get(lang) or next((x["id"] for x in LIBS.values() if x["lang"] == lang), None)


def lib_root(lib: str | None, lang: str) -> Path:
    """Ordner einer Bibliothek aus Sicht von ABW; ohne Bibliothek oder Ordner der Ordner der Sprache."""
    x = LIBS.get(lib or main_lib(lang) or "")
    return x["root"] if x and x["root"] else LIBRARY_ROOT[lang]


def content_view() -> list[dict]:
    """Sprachen der Hörbücher für die Oberfläche: Kürzel, Name (übersetzt dort) und Erkennung am Bibliotheksnamen."""
    return [{"code": x.code, "name": x.name, "library": x.library} for x in langs.LANGS]


def main_lang() -> str:
    return LANGS[0]


def save(conn, values: dict[str, str | None]) -> None:
    """Werte speichern; None oder "" bei einem Schlüssel löscht den gespeicherten Wert (dann gilt wieder .env)."""
    for name, value in values.items():
        if name not in FIELDS:
            raise KeyError(name)
        if value is None:
            conn.execute("DELETE FROM setting WHERE key=?", (PREFIX + name,))
        else:
            conn.execute("INSERT OR REPLACE INTO setting(key, value) VALUES(?,?)", (PREFIX + name, str(value)))
    reload(conn)


def secret(name: str) -> str:
    """Zugangsdaten: gespeichert, sonst aus einer eingebundenen Datei (<NAME>_FILE) oder der Variable selbst."""
    if name in FIELDS:
        return raw(name)
    path = os.environ.get(name + "_FILE", "")
    return Path(path).read_text().strip() if path and Path(path).exists() else ""


def abs_token() -> str:
    return secret("ABS_API_KEY")


reload()
