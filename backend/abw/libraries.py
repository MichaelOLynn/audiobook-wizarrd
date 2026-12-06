"""Mehrere Bibliotheken in Audiobookshelf: in welcher Bibliothek ein Buch liegt oder landen soll, und wer was sieht.

Je Sprache gibt es eine Hauptbibliothek (ABS_LIBRARY_EN/DE) und beliebig viele weitere (ABS_LIBRARIES_MORE). Ein Buch
merkt sich seine Bibliothek beim Abgleich (book.library), eine Fassung die Bibliothek der meisten ihrer Bücher
(edition.library). Fehlende Bände landen in der Bibliothek ihrer Fassung, ohne Angabe in der Hauptbibliothek.
Benutzer mit verknüpftem Audiobookshelf-Konto sehen in ABW nur die Bibliotheken, die das Konto dort sieht.
"""
import json
import os
from pathlib import Path

from . import config, db


def lib_of(book) -> str | None:
    """Bibliothek eines Buchs: eigene, sonst die seiner Fassung, sonst die Hauptbibliothek der Sprache."""
    b = dict(book)
    if b.get("library"):
        return b["library"]
    c = db.conn()
    if "library" not in b and b.get("id"):
        row = c.execute("SELECT library, edition_id FROM book WHERE id=?", (b["id"],)).fetchone()
        if row:
            if row["library"]:
                return row["library"]
            b.setdefault("edition_id", row["edition_id"])
    if b.get("edition_id"):
        row = c.execute("SELECT library FROM edition WHERE id=?", (b["edition_id"],)).fetchone()
        if row and row["library"]:
            return row["library"]
    return config.main_lib(b["lang"])


def root(book) -> Path:
    """Ordner der Bibliothek eines Buchs aus Sicht von ABW."""
    return config.lib_root(lib_of(book), book["lang"])


def lib_for_path(lang: str, path: Path) -> str | None:
    """Bibliothek, unter deren Ordner ein Pfad liegt (der längste passende Ordner gewinnt)."""
    best, size = config.main_lib(lang), -1
    for x in config.LIBS.values():
        r = config.lib_root(x["id"], x["lang"])
        if x["lang"] == lang and Path(path).is_relative_to(r) and len(r.parts) > size:
            best, size = x["id"], len(r.parts)
    return best


def assign_editions(c) -> None:
    """Bibliothek jeder Fassung neu bestimmen: die, in der die meisten ihrer Bücher liegen. Fassungen ohne Bücher im
    Bestand behalten ihre Angabe (etwa die Bibliothek des Benutzers, der die Serie hinzugefügt hat)."""
    c.execute("UPDATE edition SET library=(SELECT b.library FROM book b WHERE b.edition_id=edition.id AND b.owned=1"
              " AND b.library IS NOT NULL GROUP BY b.library ORDER BY COUNT(*) DESC, b.library LIMIT 1)"
              " WHERE EXISTS (SELECT 1 FROM book b WHERE b.edition_id=edition.id AND b.owned=1 AND b.library IS NOT NULL)")


# --- Sichtbarkeit ---

def of_abs_user(a: dict) -> str | None:
    """Was ein Audiobookshelf-Konto sieht, zum Speichern in user.abs_libs: None = alle Bibliotheken."""
    p = a.get("permissions") or {}
    if a.get("type") in ("root", "admin") or p.get("accessAllLibraries", True):
        return None
    return json.dumps(sorted(a.get("librariesAccessible") or []))


def allowed(user: dict | None) -> set[str] | None:
    """Bibliotheken, die ein Benutzer in ABW sieht. None = alle (Administratoren, Konten ohne Einschränkung,
    Benutzer ohne verknüpftes Audiobookshelf-Konto)."""
    if not user or user.get("role") == "admin" or not user.get("id"):
        return None
    row = db.conn().execute("SELECT abs_user_id, abs_libs FROM user WHERE id=?", (user["id"],)).fetchone()
    if not row or not row["abs_user_id"] or row["abs_libs"] is None:
        return None
    try:
        return set(json.loads(row["abs_libs"]))
    except ValueError:
        return None


def hidden_editions(ok: set[str] | None) -> set[int]:
    if ok is None:
        return set()
    return {r["id"] for r in db.conn().execute("SELECT id, lang, library FROM edition")
            if (r["library"] or config.main_lib(r["lang"])) not in ok}


def hidden_books(ok: set[str] | None) -> set[int]:
    if ok is None:
        return set()
    rows = db.conn().execute("SELECT b.id, b.lang, b.library, e.library elib FROM book b LEFT JOIN edition e ON e.id=b.edition_id")
    return {r["id"] for r in rows if (r["library"] or r["elib"] or config.main_lib(r["lang"])) not in ok}


def default_for(user: dict | None, lang: str) -> str | None:
    """Bibliothek für eine Serie, die ein Benutzer hinzufügt: die Hauptbibliothek, wenn er sie sieht (dann None),
    sonst seine erste Bibliothek dieser Sprache."""
    ok = allowed(user)
    if ok is None or config.main_lib(lang) in ok:
        return None
    return next((x["id"] for x in config.LIBS.values() if x["lang"] == lang and x["id"] in ok), None)


def book_visible(ok: set[str] | None, book_id: int) -> bool:
    if ok is None:
        return True
    r = db.conn().execute("SELECT b.lang, b.library, e.library elib FROM book b LEFT JOIN edition e ON e.id=b.edition_id WHERE b.id=?",
                          (book_id,)).fetchone()
    return not r or (r["library"] or r["elib"] or config.main_lib(r["lang"])) in ok


def edition_visible(ok: set[str] | None, edition_id: int) -> bool:
    """Sichtbar, wenn die Fassung oder eines ihrer Bücher in einer erlaubten Bibliothek liegt (wie in api.load)."""
    if ok is None:
        return True
    c = db.conn()
    e = c.execute("SELECT lang, library FROM edition WHERE id=?", (edition_id,)).fetchone()
    if not e or (e["library"] or config.main_lib(e["lang"])) in ok:
        return True
    return any(r["library"] in ok for r in c.execute("SELECT DISTINCT library FROM book WHERE edition_id=? AND library IS NOT NULL", (edition_id,)))


def series_visible(ok: set[str] | None, series_id: int) -> bool:
    """Sichtbar, wenn eine Fassung oder ein Buch der Serie in einer erlaubten Bibliothek liegt (wie in api.load)."""
    if ok is None:
        return True
    c = db.conn()
    eds = c.execute("SELECT id, lang, library FROM edition WHERE series_id=?", (series_id,)).fetchall()
    if not eds:
        return True  # unbekannte Serie: die Schnittstelle meldet selbst «nicht gefunden»
    if any((e["library"] or config.main_lib(e["lang"])) in ok for e in eds):
        return True
    return any(r["library"] in ok for r in c.execute(
        "SELECT DISTINCT library FROM book WHERE library IS NOT NULL AND edition_id IN (SELECT id FROM edition WHERE series_id=?)", (series_id,)))


# --- Papierkorb ---

TRASH_DIR = ".abw-trash"  # Papierkorb in einer Bibliothek; Audiobookshelf überspringt Pfade mit einem Punkt-Ordner


def same_fs(src: Path, dst: Path) -> bool:
    """Liegen beide auf demselben Dateisystem (also nur Umbenennen, kein Kopieren)? dst darf noch fehlen."""
    probe = dst
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    return os.stat(src).st_dev == os.stat(probe).st_dev


def trash_for(lib_root: Path) -> Path:
    """Papierkorb für Bücher einer Bibliothek: ihr eigener (trash in ABS_LIBRARIES_MORE), sonst LIBRARY_TRASH. Liegt der auf
    einem anderen Laufwerk, dann .abw-trash in der Bibliothek selbst, damit jedes Verschieben ein Umbenennen bleibt."""
    own = next((x["trash"] for x in config.LIBS.values() if x["root"] == lib_root and x.get("trash")), None)
    want = own or config.LIBRARY_TRASH
    try:
        if not lib_root.is_dir() or same_fs(lib_root, want):
            return want
    except OSError:
        return want
    return lib_root / TRASH_DIR


def trash_root(book) -> Path:
    return trash_for(root(book))


def trash_roots() -> list[Path]:
    """Alle Papierkörbe in Gebrauch: LIBRARY_TRASH, dazu je Bibliothek ihr eigener und .abw-trash, wo es sie gibt."""
    out = [config.LIBRARY_TRASH]
    roots = [*config.LIBRARY_ROOT.values(), *(x["root"] for x in config.LIBS.values())]
    for p in [*(Path(r) / TRASH_DIR for r in roots if r), *(x["trash"] for x in config.LIBS.values() if x.get("trash"))]:
        if p not in out and p.is_dir():
            out.append(p)
    return out
