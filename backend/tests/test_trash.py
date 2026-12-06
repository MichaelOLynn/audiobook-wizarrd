"""Papierkorb je Bibliothek: Liegt eine weitere Bibliothek auf einem anderen Laufwerk als LIBRARY_TRASH, wandert das
Alte nach <Bibliothek>/.abw-trash, damit jedes Verschieben ein Umbenennen bleibt (kein «Invalid cross-device link»)."""
import errno
import json
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

import pytest

from abw import config, convert, db, importer, libraries, libsplit


class _Stat:
    """Echtes stat-Ergebnis mit anderem st_dev."""
    def __init__(self, real, dev):
        self._real, self.st_dev = real, dev

    def __getattr__(self, name):
        return getattr(self._real, name)


@pytest.fixture
def drives(tmp_path, monkeypatch):
    """NAS 1: Hauptbibliothek und LIBRARY_TRASH. NAS 2: weitere Bibliothek «litrpg» mit eigenem Dateisystem.
    os.stat meldet für NAS 2 ein anderes st_dev, os.rename scheitert über die Grenze wie beim echten NFS-Mount."""
    nas1, nas2 = tmp_path / "nas1", tmp_path / "nas2"
    main, trash, extra = nas1 / "audiobooks", nas1 / ".abw-trash", nas2 / "litrpg"
    main.mkdir(parents=True)
    extra.mkdir(parents=True)

    def on_nas2(p) -> bool:
        return Path(os.fsdecode(p)).is_relative_to(nas2)

    real_stat, real_rename = os.stat, os.rename

    def stat(p, *a, **kw):
        st = real_stat(p, *a, **kw)
        return _Stat(st, st.st_dev + 1000) if isinstance(p, (str, bytes, os.PathLike)) and on_nas2(p) else st

    def rename(src, dst, *a, **kw):
        if on_nas2(src) != on_nas2(dst):
            raise OSError(errno.EXDEV, "Invalid cross-device link", str(src), None, str(dst))
        return real_rename(src, dst, *a, **kw)

    monkeypatch.setattr(os, "stat", stat)
    monkeypatch.setattr(os, "rename", rename)
    monkeypatch.setattr(config, "LIBRARY_ROOT", {**config.LIBRARY_ROOT, "en": main})
    monkeypatch.setattr(config, "ABS_LIBRARIES", {**config.ABS_LIBRARIES, "en": "main"})
    monkeypatch.setattr(config, "LIBS", {"main": {"id": "main", "lang": "en", "root": main, "main": True},
                                         "litrpg": {"id": "litrpg", "lang": "en", "root": extra, "main": False}})
    monkeypatch.setattr(config, "LIBRARY_TRASH", trash)
    return main, trash, extra


def today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def test_trash_follows_the_filesystem_of_the_library(drives, tmp_path):
    main, trash, extra = drives
    assert libraries.trash_for(main) == trash  # wie bisher, auch solange LIBRARY_TRASH noch nicht existiert
    assert libraries.trash_for(extra) == extra / ".abw-trash"
    assert libraries.trash_root({"lang": "en", "library": "litrpg"}) == extra / ".abw-trash"
    assert libraries.trash_root({"lang": "en", "library": "main"}) == trash
    assert libraries.trash_for(tmp_path / "nicht-eingebunden") == trash  # Bibliothek fehlt: nichts raten
    assert libraries.trash_roots() == [trash]  # .abw-trash zählt erst, wenn es ihn gibt
    (extra / ".abw-trash").mkdir()
    assert libraries.trash_roots() == [trash, extra / ".abw-trash"]


def test_single_filesystem_keeps_library_trash(tmp_path, monkeypatch):
    lib = tmp_path / "lib"
    lib.mkdir()
    monkeypatch.setattr(config, "LIBRARY_TRASH", tmp_path / "trash")
    assert libraries.trash_for(lib) == tmp_path / "trash"
    monkeypatch.setattr(config, "LIBRARY_TRASH", lib / ".abw-trash")  # Grundwert liegt in der Bibliothek selbst
    monkeypatch.setattr(config, "LIBS", {"x": {"id": "x", "lang": "en", "root": lib, "main": True}})
    (lib / ".abw-trash").mkdir()
    assert libraries.trash_for(lib) == lib / ".abw-trash" and libraries.trash_roots() == [lib / ".abw-trash"]


def test_omnibus_on_other_drive_goes_to_its_library_trash(drives):
    main, trash, extra = drives
    (extra / "A/Pack").mkdir(parents=True)
    (extra / "A/Pack/pack.m4b").write_bytes(b"x")
    text = libsplit._trash({"lang": "en", "library": "litrpg", "rel_path": "A/Pack"})
    assert (extra / ".abw-trash" / today() / "en/A/Pack/pack.m4b").is_file() and not (extra / "A/Pack").exists()
    assert f"({today()}/en/A/Pack)" in text and not trash.exists()


def test_leftover_part_folder_on_other_drive(drives):
    main, trash, extra = drives
    target = extra / "S" / "Book 3"
    stale = target.with_name("." + target.name + ".abw-teil")
    stale.mkdir(parents=True)
    (stale / "half.m4b").write_bytes(b"x")

    @importer._frees_teil
    def attempt():
        importer.teil_dir(target, "en")

    attempt()
    assert [p.name for p in (extra / ".abw-trash").rglob("half.m4b")] == ["half.m4b"] and not trash.exists()


def test_replace_on_other_drive_moves_old_folder_to_library_trash(drives, tmp_path, monkeypatch):
    main, trash, extra = drives
    dl = tmp_path / "nas1" / "downloads"
    (dl / "abw-1").mkdir(parents=True)
    (dl / "abw-1" / "neu.m4b").write_bytes(b"neu")
    (extra / "S/Book 1").mkdir(parents=True)
    (extra / "S/Book 1/alt.mp3").write_bytes(b"alt")
    monkeypatch.setattr(config, "USENET_COMPLETE_ROOT", dl)
    monkeypatch.setattr(config, "IMPORT_ENABLED", True)
    book = {"lang": "en", "library": "litrpg", "rel_path": "S/Book 1", "title": "Book 1", "author": "A"}
    plan = importer.replace_plan(book, {"source": "usenet", "marker": "abw-1"})
    assert plan["trash"] == str(extra / ".abw-trash" / today() / "en/S/Book 1") and not plan["problems"]
    importer.replace(book, {"source": "usenet", "marker": "abw-1"})
    assert (extra / "S/Book 1/neu.m4b").is_file() and (extra / ".abw-trash" / today() / "en/S/Book 1/alt.mp3").is_file()


def test_convert_overview_and_purge_cover_every_trash(drives):
    main, trash, extra = drives
    db.init()
    for base, day, n in ((trash, "2020-01-01", 1), (extra / ".abw-trash", "2020-01-01", 2), (extra / ".abw-trash", today(), 1)):
        for i in range(n):
            (base / day / "en" / f"B{i}").mkdir(parents=True, exist_ok=True)
            (base / day / "en" / f"B{i}" / "a.mp3").write_bytes(b"12345")
    assert [(d["day"], d["files"], d["bytes"]) for d in convert.overview()["trash"]] == [("2020-01-01", 3, 15), (today(), 1, 5)]
    assert convert.purge(14) == {"removed": 3, "bytes": 15}
    assert not (trash / "2020-01-01").exists() and not (extra / ".abw-trash/2020-01-01").exists()
    assert (extra / ".abw-trash" / today()).is_dir()


needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg fehlt")


def _book_on_extra(extra) -> tuple[dict, Path]:
    folder = extra / "Jonathan Brooks" / "Easter Core"
    folder.mkdir(parents=True)
    for i in (1, 2, 3):
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"sine=frequency={300 + i * 50}:duration=25", "-b:a", "64k",
                        str(folder / f"{i:02d}.mp3")], check=True)
    return {"title": "Easter Core", "author": "Jonathan Brooks", "lang": "en", "library": "litrpg",
            "rel_path": "Jonathan Brooks/Easter Core"}, folder


@needs_ffmpeg
def test_convert_in_library_on_other_drive(drives):
    main, trash, extra = drives
    book, folder = _book_on_extra(extra)
    convert.convert(book)
    assert sorted(p.name for p in folder.iterdir()) == ["Easter Core.m4b"]
    kept = extra / ".abw-trash" / today() / "en/Jonathan Brooks/Easter Core"
    assert sorted(p.name for p in kept.iterdir()) == ["01.mp3", "02.mp3", "03.mp3"] and not trash.exists()


@needs_ffmpeg
def test_failed_move_leaves_no_empty_trash_folder(drives, monkeypatch):
    main, trash, extra = drives
    book, folder = _book_on_extra(extra)
    bin_dir = extra / ".abw-trash" / today() / "en/Jonathan Brooks/Easter Core"
    rename = os.rename

    def flaky(src, dst):
        if Path(src).name == "02.mp3" and Path(dst).is_relative_to(bin_dir):
            raise OSError(errno.EIO, "Eingabe-/Ausgabefehler")
        return rename(src, dst)

    monkeypatch.setattr(os, "rename", flaky)
    with pytest.raises(OSError):
        convert.convert(book)
    assert sorted(p.name for p in folder.iterdir()) == ["01.mp3", "02.mp3", "03.mp3"]  # alles zurück, keine M4B
    assert not (extra / ".abw-trash" / today()).exists()  # ein neuer Versuch am selben Tag geht
    assert not convert.plan(book)["problems"]


def test_plan_reports_trash_folder_of_today_before_encoding(drives):
    main, trash, extra = drives
    folder = extra / "A/B"
    folder.mkdir(parents=True)
    for n in ("01.mp3", "02.mp3"):
        (folder / n).write_bytes(b"x")
    (extra / ".abw-trash" / today() / "en/A/B").mkdir(parents=True)
    assert convert.plan({"title": "B", "lang": "en", "library": "litrpg", "rel_path": "A/B"})["problems"] == [
        "Im Papierkorb liegt heute schon ein Ordner dieses Buches"]


def test_own_trash_of_a_library(drives, tmp_path, monkeypatch):
    main, trash, extra = drives
    own, wrong = extra.parent / "papierkorb", trash / "litrpg"
    monkeypatch.setitem(config.LIBS["litrpg"], "trash", own)
    assert libraries.trash_for(extra) == own and libraries.trash_for(main) == trash
    assert libraries.trash_roots() == [trash]
    (extra / "A/Pack").mkdir(parents=True)
    libsplit._trash({"lang": "en", "library": "litrpg", "rel_path": "A/Pack"})
    assert (own / today() / "en/A/Pack").is_dir() and libraries.trash_roots() == [trash, own]
    monkeypatch.setitem(config.LIBS["litrpg"], "trash", wrong)  # anderes Laufwerk: automatisch statt scheitern
    assert libraries.trash_for(extra) == extra / ".abw-trash"
    monkeypatch.setitem(config.LIBS["litrpg"], "root", main)  # gleiches Laufwerk: der eigene geht vor LIBRARY_TRASH
    assert libraries.trash_for(main) == wrong


def test_nested_trash_is_not_counted_twice(drives, monkeypatch):
    main, trash, extra = drives
    db.init()
    own = trash / "litrpg"
    monkeypatch.setitem(config.LIBS["litrpg"], "trash", own)
    (own / "2020-01-01").mkdir(parents=True)
    (own / "2020-01-01/a.mp3").write_bytes(b"12345")
    assert convert.overview()["trash"] == [{"day": "2020-01-01", "files": 1, "bytes": 5}]


@pytest.mark.parametrize("path, ok", [("", True), ("/t/litrpg", True), ("/lib/x/.abw-trash", True), ("/lib/x/.bin/a", True), ("t", False),
                                      ("/", False), ("/lib/x", False), ("/lib/x/trash", False), ("/lib/x/../x/trash", False)])
def test_own_trash_setting_is_checked(path, ok):
    row = {"id": "x", "lang": "en", "root": "/lib/x", "trash": path}
    assert config.trash_ok(row) is ok
    assert config.parse_libs(json.dumps([row]))[0]["trash"] == (path if ok else "")


def test_own_trash_is_saved_by_the_api():
    from fastapi.testclient import TestClient
    from abw.api import app, auth
    db.init()
    c = db.conn()
    c.execute("INSERT OR IGNORE INTO user(id, name, hash, role, created) VALUES(1, 'admin', 'x', 'admin', datetime('now'))")
    client = TestClient(app, cookies={auth.COOKIE: auth.open_session(1)})

    def save(path):
        row = {"id": "x", "lang": "en", "root": "/lib/x", "trash": path}
        return client.put("/api/config", json={"values": {"ABS_LIBRARIES_MORE": json.dumps([row])}})

    try:
        bad = save("/lib/x/trash")
        assert bad.status_code == 400 and "Papierkorb" in bad.json()["detail"] and "x" not in config.LIBS
        assert save("/lib/x/.weg").status_code == 200 and config.LIBS["x"]["trash"] == Path("/lib/x/.weg")
    finally:
        config.save(c, {"ABS_LIBRARIES_MORE": None})
