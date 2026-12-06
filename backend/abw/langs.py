"""Sprachen der Hörbücher. Alles, was ABW über eine Sprache wissen muss, steht hier in einem Eintrag: Name im Audible-Katalog,
Name in Meldungen und in Audiobookshelf, Standard-Store und woran ein Release dieser Sprache zu erkennen ist. Eine weitere
Sprache ist ein weiterer Eintrag; Einstellungen, Bewertung, Fassungen und Oberfläche richten sich danach.
"""
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class Lang:
    code: str                       # Kürzel in Datenbank und API: «de»
    audible: str                    # Sprache im Audible-Katalog: «german»
    name: str                       # Name in Meldungen (übersetzt wird beim Ausliefern, siehe i18n.py): «Deutsch»
    abs: str                        # Sprache in den Metadaten für Audiobookshelf: «German»
    region: str                     # Standard-Store (Schlüssel in config.REGIONS)
    chapters: str = "us"            # Region beim Abruf der Kapitel
    # Wörter im Releasenamen, die ihn als diese Sprache kennzeichnen (nach scoring.words(), ohne Akzente)
    words: frozenset = frozenset()
    # Wörter, die nur die Sprache selbst nennen («German», «Deutsch»): Kennzeichen bei E-Books
    names: frozenset = frozenset()
    phrases: tuple = ()             # Wortfolgen im Namen (nach scoring.plain()): «livre audio»
    tag: str = ""                   # Szene-Kürzel, nur gross geschrieben und abgetrennt: «-DE-», «[FR]»
    # Kleine Wörter dieser Sprache: im Namen eines englischen Buchs ein Hinweis auf eine Übersetzung. Nur sichere Wörter,
    # die in englischen Titeln und Namen nicht vorkommen
    small: frozenset = frozenset()
    # Erkennung am Namen einer Bibliothek in Audiobookshelf (Gross- und Kleinschreibung egal)
    library: str = ""
    # Zusätze in Serien- und Buchtiteln bei Audible, die nur die Sprache nennen («(German Edition)»), nach db.norm()-Vorstufe
    edition: tuple = ()

    @property
    def adj(self) -> str:
        """Name als Adjektiv: «deutsch» in «als deutsch gekennzeichnet», «deutsche Ausgabe» mit Endung im Text."""
        return self.name.lower()


def _w(text: str) -> frozenset:
    return frozenset(text.split())


# Reihenfolge: Englisch zuerst (Original der meisten Übersetzungen), danach in der Reihenfolge der Einführung
LANGS: tuple[Lang, ...] = (
    Lang("en", "english", "Englisch", "English", "us", "us",
         library=r"english|englisch|\ben\b", edition=(r"(?:english|englische?) (?:edition|ausgabe)",)),
    # «ungekrzt»: Umlaut beim Hochladen verloren. «Sammelpack», «Folge»: nur in deutschen Releases üblich
    Lang("de", "german", "Deutsch", "German", "de", "de",
         words=_w("german deutsch ger hoerbuch horbuch ungekurzt gekurzt ungekuerzt gekuerzt ungekrzt gekrzt sammelpack sammelband "
                  "sammelbox gesamtausgabe komplettausgabe komplettpaket gesamtpaket folge folgen"),
         names=_w("german deutsch ger"), tag="DE",
         # «Beren und Lúthien» ist die deutsche Ausgabe von «Beren and Lúthien». Ohne «die», «den», «des», «von»: kommen in
         # englischen Titeln und Namen vor
         small=_w("und das dem der eine vom zum zur"),
         library=r"deutsch|german|\bde\b", edition=(r"(?:german|deutsche?) (?:edition|ausgabe)",)),
    # «FRENCH», «VF» (version française), «Livre audio», Szene-Kürzel «-FR-»
    Lang("fr", "french", "Französisch", "French", "fr", "fr",
         words=_w("french francais vf vff audiolivre livreaudio"), names=_w("french francais"),
         phrases=("livre audio",), tag="FR",
         library=r"fran[cç]ais|french|franz[oö]sisch|\bfr\b", edition=(r"(?:french) (?:edition|ausgabe)", r"(?:edition) francaise")),
    # Niederländische Hörbücher führt Audible in den Katalogen von audible.de und audible.com (kein eigener Store), meist
    # mit «(Dutch Edition)» im Titel. Releases: «Dutch», «Nederlands», «Luisterboek», «Onverkort», Szene-Kürzel «-NL-»
    Lang("nl", "dutch", "Niederländisch", "Dutch", "de", "de",
         words=_w("dutch nederlands nederlandse nederlandstalig luisterboek luisterboeken onverkort"),
         names=_w("dutch nederlands nederlandstalig"), tag="NL",
         # ohne «de», «van», «en»: kommen in englischen Titeln und Namen vor
         small=_w("het een voor naar niet"),
         library=r"nederlands|dutch|niederl[aä]ndisch|\bnl\b", edition=(r"(?:dutch|nederlandse?) (?:edition|editie|ausgabe)",)),
)
BY_CODE: dict[str, Lang] = {x.code: x for x in LANGS}
CODES: tuple[str, ...] = tuple(BY_CODE)


def get(code: str) -> Lang:
    return BY_CODE[code]


def edition_mark(text: str) -> bool:
    """Nennt der Name einen Sprachzusatz wie «(German Edition)»?"""
    t = unicodedata.normalize("NFKD", (text or "").lower())
    return bool(edition_rx().search("".join(ch for ch in t if not unicodedata.combining(ch))))


@lru_cache(maxsize=1)
def edition_rx() -> re.Pattern:
    """Sprachzusatz in Klammern («(German Edition)», «(édition française)») in schon klein geschriebenem Text ohne Akzente."""
    return re.compile(r"\((?:" + "|".join(e for x in LANGS for e in x.edition) + r")\)")
