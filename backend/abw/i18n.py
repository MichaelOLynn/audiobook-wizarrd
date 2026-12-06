"""Sprache der Meldungen an die Oberfläche. Der Code schreibt Deutsch; locales/en.json und locales/fr.json enthalten die
englischen und französischen Fassungen. Meldungen mit eingesetzten Werten stehen dort als Vorlage mit {0}, {1} …,
z. B. "Band {0} fehlt" -> "Volume {0} is missing". Fehlt eine französische Fassung, gilt die englische.
Die Oberfläche schickt ihre Sprache im Header X-ABW-Lang; ohne diesen Header gilt Accept-Language des Browsers,
ohne beide bleibt es Deutsch."""
import json
import re
import threading
from contextvars import ContextVar
from datetime import date
from functools import lru_cache
from pathlib import Path

lang: ContextVar[str] = ContextVar("abw_lang", default="de")
# Reihenfolge im Datum, wie die Oberfläche sie aufgelöst hat (Header X-ABW-Date): Tag-Monat-Jahr, Monat-Tag-Jahr oder ISO
order: ContextVar[str] = ContextVar("abw_date_order", default="dmy")
DATE_FORMATS = ("auto", "dmy", "mdy", "ymd")
TIME_FORMATS = ("auto", "24", "12")
ORDERS = ("dmy", "mdy", "ymd")
LANGS = ("de", "en", "fr")
_DIR = Path(__file__).with_name("locales")
# Je Sprache genaue Treffer und Vorlagen. Eine Tabelle wird erst eingetragen, wenn sie vollständig geladen ist: sonst
# übersetzt eine gleichzeitige Anfrage gegen halb gefüllte Vorlagen, und lru_cache behält das deutsche Ergebnis.
_tables: dict[str, tuple[dict[str, str], list[tuple[re.Pattern, str]]]] = {}
_lock = threading.Lock()


def _read(file: Path) -> tuple[dict[str, str], list[tuple[re.Pattern, str]]]:
    exact: dict[str, str] = {}
    patterns: list[tuple[re.Pattern, str]] = []
    if not file.is_file():
        return exact, patterns
    data = json.loads(file.read_text(encoding="utf-8"))
    for de, to in data.items():
        if not to:
            continue
        if re.search(r"\{\d+\}", de):
            if len(re.findall(r"[A-Za-zÄÖÜäöüß]", re.sub(r"\{\d+\}", "", de))) < 2:
                continue  # zu allgemein («{0}: {1}»), würde auch Buchtitel treffen
            parts = re.split(r"(\{\d+\})", de)
            # Nach «Band »/«Bände » steht eine Bandnummer: sonst träfe «Band {0} {1}» auch Serien wie «Band of Brothers»
            rx = "".join((f"(?P<p{p[1:-1]}>\\d.*?)" if re.search(r"\bB(?:and|ände|änden) $", parts[i - 1]) else f"(?P<p{p[1:-1]}>.*?)")
                         if re.fullmatch(r"\{\d+\}", p) else re.escape(p) for i, p in enumerate(parts))
            patterns.append((re.compile("^" + rx + "$", re.S), to))
        else:
            exact[de] = to
    patterns.sort(key=lambda x: -len(x[0].pattern))  # genauere Vorlagen zuerst
    return exact, patterns


def _table(code: str) -> tuple[dict[str, str], list[tuple[re.Pattern, str]]]:
    """Übersetzungstabelle einer Sprache, beim ersten Gebrauch genau einmal und vollständig geladen."""
    t = _tables.get(code)
    if t is None:
        with _lock:
            t = _tables.get(code)
            if t is None:
                t = _read(_DIR / f"{code}.json")
                _tables[code] = t
    return t


def tr(text: str, to: str | None = None, date_order: str | None = None) -> str:
    """Deutsche Meldung in die gewünschte Sprache und mit Daten im gewünschten Format (Standard: wie die laufende Anfrage)."""
    if not isinstance(text, str):
        return text
    to = to or lang.get()
    done = _en(text) if to == "en" else _fr(text) if to == "fr" else text
    return redate(done, to, date_order or order.get())


_DATE = re.compile(r"\b(\d{2})\.(\d{2})\.(\d{4})\b")


def fmt_date(d, to: str | None = None, date_order: str | None = None, year: bool = True) -> str:
    """Datum (date oder «JJJJ-MM-TT») im gewünschten Format: 01.02.2027, 01/02/2027, 02/01/2027 oder 2027-02-01.
    Ohne Jahr: 1.2., 1/2, 2/1 oder 02-01."""
    if isinstance(d, str):
        d = date.fromisoformat(d[:10])
    to, o = to or lang.get(), date_order or order.get()
    if o == "ymd":
        return f"{d:%Y-%m-%d}" if year else f"{d:%m-%d}"
    first, second = (d.month, d.day) if o == "mdy" else (d.day, d.month)
    if not year:
        return f"{first}.{second}." if to == "de" and o == "dmy" else f"{first}/{second}"
    sep = "." if to == "de" and o == "dmy" else "/"
    return f"{first:02d}{sep}{second:02d}{sep}{d.year}"


def redate(text: str, to: str = "de", date_order: str = "dmy") -> str:
    """Daten im deutschen Format (TT.MM.JJJJ) in gespeicherten Meldungen umstellen."""
    if date_order == "dmy" and to == "de" or "." not in text:
        return text

    def one(m):
        try:
            return fmt_date(date(int(m.group(3)), int(m.group(2)), int(m.group(1))), to, date_order)
        except ValueError:
            return m.group(0)  # keine gültige Angabe, z. B. eine Versionsnummer
    return _DATE.sub(one, text)


def _value(v: str, to: str = "en") -> str:
    """Eingesetzter Wert einer Vorlage: auf Englisch wird das Dezimalkomma zum Punkt («5,0 Sterne» -> «5.0 stars»),
    Französisch behält es; sonst übersetzen."""
    if re.fullmatch(r"-?\d+,\d+", v):
        return v.replace(",", ".") if to == "en" else v
    return _en(v) if to == "en" else _fr(v)


@lru_cache(maxsize=20000)
def _en(text: str) -> str:
    return _translate(text, *_table("en"), "en")


@lru_cache(maxsize=20000)
def _fr(text: str) -> str:
    """Französisch; Meldungen ohne französische Fassung erscheinen auf Englisch statt auf Deutsch."""
    done = _translate(text, *_table("fr"), "fr")
    return done if done != text else _en(text)


def _translate(text: str, exact: dict[str, str], patterns: list, to: str) -> str:
    if text in exact:
        return exact[text]
    for rx, tpl in patterns:
        m = rx.match(text)
        if m:
            # eingesetzte Teile können selbst Meldungen sein («{0}. Abweichung …» mit «9 h, Audible nennt …»)
            return re.sub(r"\{(\d+)\}", lambda g: _value(m.group("p" + g.group(1)), to), tpl)
    # Aus Sätzen zusammengesetzte Meldung («Bestand: … Neu: … Audible nennt …»): Satz für Satz
    parts = re.split(r"(\.\s+|;\s+)", text)
    if len(parts) > 1:
        out = []
        for i, part in enumerate(parts):
            if i % 2 or not part.strip():
                out.append(part)  # Trennzeichen
                continue
            core = part[:-1] if part.endswith(".") and len(part) > 1 else part
            done = _en(core) if to == "en" else _fr(core)
            out.append(done + part[len(core):] if done != core else part)
        return "".join(out)
    return text


def pick(header: str | None, default: str = "de") -> str:
    """Erste unterstützte Sprache aus «en», «fr-CA» oder einer Accept-Language-Liste («fr-FR,fr;q=0.9,en;q=0.8»)."""
    for part in (header or "").split(","):
        code = part.split(";")[0].strip()[:2].lower()
        if code in LANGS:
            return code
    return default


def pick_request(headers) -> str:
    """Sprache einer Anfrage: X-ABW-Lang der Oberfläche, sonst die Sprache des Browsers (Accept-Language; eine dort nicht
    unterstützte Sprache ergibt Englisch), ohne beide Deutsch (Skripte, alte App-Versionen)."""
    if headers.get("x-abw-lang"):
        return pick(headers.get("x-abw-lang"))
    if headers.get("accept-language"):
        return pick(headers.get("accept-language"), "en")
    return "de"


def pick_order(header: str | None) -> str:
    return header if header in ORDERS else "dmy"


def needed(to: str | None = None, date_order: str | None = None) -> bool:
    """Muss eine Antwort umgeschrieben werden (Englisch oder anderes Datumsformat)?"""
    return (to or lang.get()) != "de" or (date_order or order.get()) != "dmy"


# Felder in API-Antworten, die Meldungen enthalten (Aufgaben, Prüfgründe, Trefferbewertung, Quellen, Hörverlauf).
# Titel, Autoren und Serien stehen in anderen Feldern und bleiben unberührt.
FIELDS = {"name", "description", "message", "text", "error", "why", "hint", "progress", "reason", "detail", "note",
          "weekday", "labels", "label", "plan_text", "status_text", "sync_error",
          "genres", "tags", "tag", "best_why", "asin_why", "problems"}


def tr_tree(obj, to: str | None = None, date_order: str | None = None):
    """Übersetzt in verschachtelten Antworten die Werte der Felder aus FIELDS und stellt deren Daten um."""
    to, o = to or lang.get(), date_order or order.get()
    if not needed(to, o):
        return obj
    if isinstance(obj, list):
        return [tr_tree(x, to, o) for x in obj]
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k in FIELDS and isinstance(v, str):
                out[k] = tr(v, to, o)
            elif k in FIELDS and isinstance(v, list) and all(isinstance(x, str) for x in v):
                out[k] = [tr(x, to, o) for x in v]
            else:
                out[k] = tr_tree(v, to, o)
        return out
    return obj
