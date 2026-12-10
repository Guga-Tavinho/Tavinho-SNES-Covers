"""Motor da SNES Cover Tools: le o cartao SD do Super EverDrive (SNES), associa uma
capa a cada jogo, converte e grava o SEVD/COVERS.BIN.

Regras da firmware de capas (os-capas-v3 ou mais nova):
  - todas as capas ficam num arquivo so, SEVD/COVERS.BIN, na raiz do cartao;
  - a capa de um jogo e achada pelo nome do arquivo da ROM, sem a pasta: dois jogos
    com o mesmo nome (em pastas diferentes) usam a mesma capa;
  - no maximo 4000 capas (3851 se alguma for vertical);
  - o console mostra no maximo 200 itens por pasta (jogos, pastas e outros arquivos,
    inclusive os ocultos);
  - o console ordena cada pasta so pelas 2 primeiras letras do nome: a ordem completa
    depende da ordem em que os itens estao gravados no cartao (veja "Ordem alfabetica").
"""

from __future__ import annotations

import csv
import json
import os
import re
import shutil
import stat
import unicodedata
from concurrent.futures import Executor, as_completed
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable

from PIL import Image

import snes_cov as cov
import snes_online as online

ENGINE_VERSION = cov.ENGINE_VERSION
ROM_EXTS = {".sfc", ".smc", ".fig", ".swc"}
SAVE_EXTS = (".srm", ".sav")  # vao junto com a ROM ao organizar
MAX_ENTRIES_DIR = 200
MAX_COVERS = cov.MAX_COVERS
BIN_DIR = "SEVD"
BIN_NAME = "COVERS.BIN"
NO_COVER = "-"
MAP_FILE_NAME = "cover-map.csv"
STYLE_FILE_NAME = "cover-styles.json"
SKIP_DIRS = {"system volume information", "$recycle.bin"}

Style = cov.Style


def app_data_dir() -> Path:
    override = os.environ.get("SNES_COVER_TOOLS_HOME")
    if override:
        path = Path(override)
    else:
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or str(Path.home())
        path = Path(base) / "SNES-Cover-Tools"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _hidden(entry: os.DirEntry) -> bool:
    if entry.name.startswith("."):
        return True
    try:
        attrs = entry.stat(follow_symlinks=False).st_file_attributes  # type: ignore[attr-defined]
    except (AttributeError, OSError):
        return False
    return bool(attrs & stat.FILE_ATTRIBUTE_HIDDEN)


# ---------------------------------------------------------------------------
# Modelo


@dataclass
class Folder:
    path: Path
    rel: str  # "" = raiz
    games: int = 0
    entries: int = 0  # itens que o console lista (pastas, jogos e outros arquivos, inclusive ocultos)
    ordered: bool = True  # itens na ordem em que o console vai listar certo

    @property
    def label(self) -> str:
        return self.rel or "/"


@dataclass
class Game:
    rom: Path
    rel: str
    stem: str
    folder: Folder
    hash: int
    on_sd: bool = False  # o COVERS.BIN do cartao tem capa para este nome
    cover: Path | None = None
    source: str = ""  # "auto", "manual", "none" (sem capa por escolha) ou ""
    twin: str = ""  # outro jogo com o mesmo nome (em outra pasta): os dois usam a mesma capa

    @property
    def has_cover(self) -> bool:
        return self.cover is not None

    @property
    def keeps_sd(self) -> bool:
        """Sem capa escolhida aqui: fica a capa que ja esta no cartao."""
        return self.cover is None and self.on_sd and self.source != "none"

    @property
    def will_have_cover(self) -> bool:
        return self.cover is not None or self.keeps_sd


@dataclass
class Library:
    root: Path | None = None
    cover_dir: Path | None = None
    games: list[Game] = field(default_factory=list)
    folders: dict[str, Folder] = field(default_factory=dict)
    images: list[Path] = field(default_factory=list)
    used_images: set[Path] = field(default_factory=set)
    styles: dict[str, dict] = field(default_factory=dict)  # nome da imagem (maiusculas) -> ajuste
    manual: dict[str, str] = field(default_factory=dict)  # rel do jogo (maiusculas) -> capa ou NO_COVER
    map_errors: list[str] = field(default_factory=list)
    bin: dict[int, cov.Entry] = field(default_factory=dict)  # capas do COVERS.BIN do cartao
    bin_path: Path | None = None
    bin_error: str = ""
    default_fmt: str = "h"

    def orphans(self) -> list[int]:
        """Capas no COVERS.BIN sem nenhum jogo com o mesmo nome no cartao."""
        used = {g.hash for g in self.games}
        return [h for h in self.bin if h not in used]

    def plan(self) -> dict[int, str]:
        """O que vai acontecer com cada nome: "new" (capa escolhida aqui), "keep" ou "remove"."""
        out: dict[int, str] = {}
        for g in self.games:
            state = out.get(g.hash)
            if g.cover is not None:
                out[g.hash] = "new"
            elif state is None:
                out[g.hash] = "remove" if (g.source == "none" and g.on_sd) else ("keep" if g.on_sd else "")
        for h in self.bin:
            out.setdefault(h, "keep")
        return out

    def covers_after(self) -> int:
        return sum(1 for v in self.plan().values() if v in ("new", "keep"))


# ---------------------------------------------------------------------------
# Varredura


def scan_images(cover_dir: Path | None) -> list[Path]:
    if cover_dir is None or not cover_dir.is_dir():
        return []
    return sorted((p for p in cover_dir.iterdir() if p.is_file() and p.suffix.lower() in online.COVER_EXTS), key=lambda p: p.name.upper())


def find_bin(root: Path | None) -> Path | None:
    """SEVD/COVERS.BIN do cartao (sem diferenciar maiusculas), ou None."""
    if root is None:
        return None
    try:
        for d in os.scandir(root):
            if d.is_dir() and d.name.upper() == BIN_DIR:
                for f in os.scandir(d.path):
                    if f.is_file() and f.name.upper() == BIN_NAME:
                        return Path(f.path)
    except OSError:
        pass
    return None


def bin_target(root: Path) -> Path:
    found = find_bin(root)
    if found is not None:
        return found
    try:
        for d in os.scandir(root):
            if d.is_dir() and d.name.upper() == BIN_DIR:
                return Path(d.path) / BIN_NAME
    except OSError:
        pass
    return root / BIN_DIR / BIN_NAME


def scan_card(root: Path | None, stop: Callable[[], bool] | None = None) -> tuple[list[Game], dict[str, Folder]]:
    games: list[Game] = []
    folders: dict[str, Folder] = {}
    if root is None or not root.is_dir():
        return games, folders

    def walk(path: Path, rel: str) -> None:
        if stop and stop():
            raise InterruptedError()
        folder = Folder(path, rel)
        folders[rel] = folder
        subdirs: list[tuple[Path, str]] = []
        roms: list[Path] = []
        try:
            entries = list(os.scandir(path))
        except OSError:
            return
        for e in entries:
            if e.name.lower().endswith(SORT_SUFFIX):
                continue
            folder.entries += 1  # o console lista tudo, ate os ocultos
            try:
                is_dir = e.is_dir(follow_symlinks=False)
            except OSError:
                continue
            if is_dir:
                if e.name.lower() not in SKIP_DIRS and not _hidden(e):
                    subdirs.append((Path(e.path), f"{rel}/{e.name}" if rel else e.name))
                continue
            if os.path.splitext(e.name)[1].lower() in ROM_EXTS and not _hidden(e):
                roms.append(Path(e.path))
        for rom in roms:
            games.append(Game(rom=rom, rel=f"{rel}/{rom.name}" if rel else rom.name, stem=rom.stem, folder=folder,
                              hash=cov.name_hash(rom.name)))
        folder.games = len(roms)
        folder.ordered = in_order(path)
        for sub, sub_rel in subdirs:
            walk(sub, sub_rel)

    walk(root, "")
    games.sort(key=lambda g: (g.folder.rel.casefold(), g.stem.casefold()))
    seen: dict[int, Game] = {}
    for g in games:  # mesmo nome em outra pasta: o console usa a mesma capa
        first = seen.setdefault(g.hash, g)
        if first is not g:
            g.twin, first.twin = first.rel, first.twin or g.rel
    return games, folders


def folder_entries(folder: Path) -> list[tuple[str, bool]]:
    """Itens de uma pasta na ordem em que o console mostra (no maximo 200)."""
    try:
        items = _raw_entries(folder)
    except OSError:
        return []
    items = items[:MAX_ENTRIES_DIR]
    return [items[i] for i in console_order(items)]


def looks_like_everdrive(root: str | Path) -> bool:
    """Cartao do Super EverDrive? (nao confunde com o do Mega Drive ou do Master System)."""
    p = Path(root)
    try:
        names = {e.name.lower(): e for e in os.scandir(p)}
        if "edmd" in names or "msos.mso" in names:
            return False
        if "sevd" in names and names["sevd"].is_dir():
            return True
        if any(n.startswith("os-") and n.endswith(".smc") for n in names):
            return True
        for base in [p] + [Path(e.path) for e in names.values() if e.is_dir() and not _hidden(e)][:40]:
            for e in os.scandir(base):
                if e.is_file() and os.path.splitext(e.name)[1].lower() in (".sfc", ".smc"):
                    return True
    except OSError:
        return False
    return False


# ---------------------------------------------------------------------------
# Escolhas manuais (CSV: colunas cover,rom) e ajuste de cada capa


def read_manual_map(path: Path | None) -> dict[str, str]:
    result: dict[str, str] = {}
    if path is None or not path.is_file():
        return result
    text = path.read_text(encoding="utf-8-sig")
    for row in csv.DictReader(text.splitlines()):
        lower = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
        cover, rom = lower.get("cover", ""), lower.get("rom", "")
        if rom and cover:
            result[rom.replace("\\", "/")] = cover
    return result


def write_manual_map(path: Path, manual: dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["cover", "rom"])
        for rom, cover in sorted(manual.items(), key=lambda kv: kv[0].upper()):
            w.writerow([cover, rom])


def read_styles(path: Path | None) -> dict[str, dict]:
    if path is None or not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
        styles = raw.get("covers", {}) if isinstance(raw, dict) else {}
        return {k.upper(): v for k, v in styles.items() if isinstance(v, dict)}
    except (OSError, ValueError, TypeError):
        return {}


def save_style(path: Path, image: Path, value: dict | None) -> None:
    """Guarda o ajuste desta capa (None ou {} = volta ao padrao)."""
    raw: dict = {}
    if path.is_file():
        try:
            raw = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            raw = {}
    styles = raw.get("covers") if isinstance(raw.get("covers"), dict) else {}
    for key in [k for k in styles if k.upper() == image.name.upper()]:
        styles.pop(key, None)
    if value:
        styles[image.name] = value
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"version": 1, "covers": styles}, indent=1, ensure_ascii=False), encoding="utf-8")


def style_dict(lib: Library, image: Path) -> dict:
    return dict(lib.styles.get(image.name.upper(), {}))


def style_for(lib: Library, image: Path) -> Style:
    """Ajuste efetivo da capa: o escolhido para ela, senao o padrao."""
    raw = lib.styles.get(image.name.upper(), {})
    fmt = raw.get("fmt") if raw.get("fmt") in cov.FORMATS else lib.default_fmt
    fit = raw.get("fit") if raw.get("fit") in cov.FITS else "crop"
    box = raw.get("box_" + fmt)
    box = tuple(float(v) for v in box) if isinstance(box, list) and len(box) == 4 else None
    if fit == "manual" and box is None:
        fit = "crop"
    try:
        sharp = int(raw.get("sharp", cov.SHARP_DEFAULT))
    except (TypeError, ValueError):
        sharp = cov.SHARP_DEFAULT
    if sharp:
        sharp = max(cov.SHARP_MIN, min(cov.SHARP_MAX, sharp))
    return Style(fmt, fit, box if fit == "manual" else None, sharp)


def has_style(lib: Library, image: Path) -> bool:
    return bool(lib.styles.get(image.name.upper()))


# ---------------------------------------------------------------------------
# Associacao


def build_library(root: Path | None, cover_dir: Path | None, map_path: Path | None, style_path: Path | None,
                  variants: bool = True, default_fmt: str = "h") -> Library:
    lib = Library(root=root, cover_dir=cover_dir, default_fmt=default_fmt if default_fmt in cov.FORMATS else "h")
    lib.games, lib.folders = scan_card(root)
    lib.images = scan_images(cover_dir)
    lib.styles = read_styles(style_path)
    load_bin(lib)
    try:
        lib.manual = {k.upper(): v for k, v in read_manual_map(map_path).items()}
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        lib.map_errors.append(str(exc))
    rematch(lib, variants)
    return lib


def load_bin(lib: Library) -> None:
    lib.bin, lib.bin_error = {}, ""
    lib.bin_path = find_bin(lib.root)
    if lib.bin_path is not None:
        try:
            lib.bin = cov.read_bin(lib.bin_path.read_bytes())
        except (OSError, ValueError) as exc:
            lib.bin_error = str(exc)
    for g in lib.games:
        g.on_sd = g.hash in lib.bin


def _local_list(images: list[Path]) -> tuple[list[online.OnlineCover], dict[str, Path]]:
    covers = [online.OnlineCover(p.name, 0, "local") for p in images]
    return covers, {p.name: p for p in images}


def rematch(lib: Library, variants: bool = True) -> None:
    covers, by_name = _local_list(lib.images)
    by_lower = {p.name.lower(): p for p in lib.images}
    for g in lib.games:
        g.cover, g.source = None, ""
        value = lib.manual.get(g.rel.upper())
        if value == NO_COVER:
            g.source = "none"
            continue
        if value is not None:
            path = by_lower.get(Path(value).name.lower()) if "/" not in value and "\\" not in value else None
            if path is None and Path(value).is_file():
                path = Path(value)
            if path is None:
                lib.map_errors.append(f"{g.rel}: {value}")
            else:
                g.cover, g.source = path, "manual"
                continue
        # Uma capa que ja esta no cartao so e trocada automaticamente por outra de nome igual,
        # nunca por uma associada so pelo titulo (outra regiao ou versao).
        best = online.best_match(g.stem, covers, variants and not g.on_sd)
        if best is not None:
            g.cover, g.source = by_name[best.name], "auto"
    lib.used_images = {g.cover for g in lib.games if g.cover is not None}


def set_manual(lib: Library, game: Game, cover: Path | None, map_path: Path) -> None:
    """cover=None marca o jogo como 'sem capa'."""
    if cover is None:
        value = NO_COVER
    elif lib.cover_dir is not None and cover.parent.resolve() == lib.cover_dir.resolve():
        value = cover.name
    else:
        value = str(cover)
    lib.manual[game.rel.upper()] = value
    _save_manual(lib, map_path)


def clear_manual(lib: Library, game: Game, map_path: Path) -> None:
    lib.manual.pop(game.rel.upper(), None)
    _save_manual(lib, map_path)


def _save_manual(lib: Library, map_path: Path) -> None:
    by_upper = {g.rel.upper(): g.rel for g in lib.games}
    write_manual_map(map_path, {by_upper.get(k, k): v for k, v in lib.manual.items()})


def suggest_covers(lib: Library, game: Game, limit: int = 60) -> list[Path]:
    """Capas parecidas com o nome do jogo, melhores primeiro."""
    target = online.title_key(game.stem)
    words = [w for w in _words(game.stem) if len(w) > 1]
    scored = []
    for image in lib.images:
        tk = online.title_key(image.stem)
        if tk == target:
            score = 1000
        elif target and (tk.startswith(target) or target.startswith(tk)):
            score = 500
        else:
            iw = set(_words(image.stem))
            score = sum(10 for w in words if w in iw)
        if score > 0:
            scored.append((-score, image.name.upper(), image))
    scored.sort()
    return [s[2] for s in scored[:limit]]


def _words(text: str) -> list[str]:
    text = re.sub(r"[\(\[][^\)\]]*[\)\]]", " ", text)
    return [w for w in re.split(r"[^a-z0-9]+", text.lower()) if w]


# ---------------------------------------------------------------------------
# Conversao com cache


class ConvertCache:
    def __init__(self, root: Path | None = None) -> None:
        self.root = root or (app_data_dir() / "cache")
        self.root.mkdir(parents=True, exist_ok=True)

    def conv(self, image: Path, style: Style) -> dict:
        return cov.convert(image, style, self.root)

    def blob(self, image: Path, style: Style) -> tuple[str, bytes]:
        conv = self.conv(image, style)
        return cov.conv_format(conv), cov.encode(conv)

    def preview(self, image: Path, style: Style) -> Image.Image:
        return cov.conv_image(self.conv(image, style))

    def clear(self) -> int:
        n = 0
        for p in self.root.glob("*.pkl"):
            p.unlink(missing_ok=True)
            n += 1
        return n


def read_sd_cover(lib: Library, game: Game) -> Image.Image | None:
    e = lib.bin.get(game.hash)
    if e is None:
        return None
    try:
        return cov.decode(e.blob, e.fmt)
    except Exception:  # noqa: BLE001
        return None


def sd_format(lib: Library, game: Game) -> str | None:
    e = lib.bin.get(game.hash)
    return e.fmt if e else None


# ---------------------------------------------------------------------------
# Gravacao


@dataclass
class Change:
    game: Game
    action: str  # "add", "replace", "remove"
    entry: cov.Entry | None = None


@dataclass
class BinWarning:
    covers: int
    limit: int


Progress = Callable[[int, int], None]
Log = Callable[[str], None]


def prepare_write(lib: Library, games: list[Game], cache: ConvertCache, progress: Progress | None = None,
                  stop: Callable[[], bool] | None = None, pool: Executor | None = None) -> tuple[list[Change], list[dict[str, str]], BinWarning | None]:
    """O que muda no COVERS.BIN para estes jogos ficarem com a capa escolhida. Nao grava nada.

    Jogos com o mesmo nome (em pastas diferentes) tem uma capa so: vale a do primeiro
    da lista que tiver capa escolhida."""
    progress = progress or (lambda *_a: None)
    wanted = {g.hash for g in games}
    owners: dict[int, Game] = {}
    for g in lib.games:
        if g.hash not in wanted:
            continue
        cur = owners.get(g.hash)
        if cur is None or (cur.cover is None and g.cover is not None):
            owners[g.hash] = g
    todo = [(h, g) for h, g in owners.items() if g.cover is not None]
    results: dict[int, tuple[str, bytes] | Exception] = {}
    total = len(todo)
    progress(0, total)
    if pool is not None and total > 1:
        futures = {pool.submit(cov.blob_task, str(g.cover), style_for(lib, g.cover), str(cache.root)): h for h, g in todo}  # type: ignore[arg-type]
        try:
            for i, fu in enumerate(as_completed(futures), start=1):
                if stop and stop():
                    raise InterruptedError()
                try:
                    results[futures[fu]] = fu.result()
                except Exception as exc:  # noqa: BLE001 - o resto continua
                    results[futures[fu]] = exc
                progress(i, total)
        finally:
            for fu in futures:
                fu.cancel()
    else:
        for i, (h, g) in enumerate(todo, start=1):
            if stop and stop():
                raise InterruptedError()
            try:
                results[h] = cache.blob(g.cover, style_for(lib, g.cover))  # type: ignore[arg-type]
            except Exception as exc:  # noqa: BLE001
                results[h] = exc
            progress(i, total)

    changes: list[Change] = []
    failures: list[dict[str, str]] = []
    for h, g in owners.items():
        old = lib.bin.get(h)
        if g.cover is not None:
            res = results.get(h)
            if isinstance(res, Exception) or res is None:
                failures.append({"image": g.cover.name, "rom": g.rel, "error": str(res)})
                continue
            entry = cov.Entry(*res)
            if old is None:
                changes.append(Change(g, "add", entry))
            elif old.fmt != entry.fmt or old.blob != entry.blob:
                changes.append(Change(g, "replace", entry))
        elif old is not None and g.source == "none" and not any(o.hash == h and o.cover is not None for o in lib.games):
            changes.append(Change(g, "remove"))

    after = dict(lib.bin)
    for c in changes:
        if c.action == "remove":
            after.pop(c.game.hash, None)
        else:
            after[c.game.hash] = c.entry  # type: ignore[assignment]
    limit = cov.limit_for(after)
    warning = BinWarning(len(after), limit) if len(after) > limit and any(c.action != "remove" for c in changes) else None
    return changes, failures, warning


def _write_file(dest: Path, data: bytes) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".tmp")
    try:
        with open(tmp, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, dest)
    finally:
        tmp.unlink(missing_ok=True)
    if dest.read_bytes() != data:
        raise OSError(f"{dest}: verificacao falhou")


def _save_bin(lib: Library, entries: dict[int, cov.Entry], backup_dir: Path | None) -> None:
    """Grava o COVERS.BIN com estas capas (sem nenhuma, apaga o arquivo)."""
    if lib.root is None:
        raise OSError("sem cartao")
    old = find_bin(lib.root)
    if old is not None and backup_dir is not None:
        backup_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(old, backup_dir / BIN_NAME)
    if entries:
        dest = bin_target(lib.root)
        _write_file(dest, cov.build_bin(entries))
        lib.bin_path = dest
    elif old is not None:
        old.unlink()
        lib.bin_path = None
    lib.bin = dict(entries)
    lib.bin_error = ""
    for g in lib.games:
        g.on_sd = g.hash in lib.bin


def apply_write(lib: Library, changes: list[Change], report_root: Path, backup: bool = True,
                progress: Progress | None = None, log: Log | None = None) -> dict:
    progress = progress or (lambda *_a: None)
    log = log or (lambda _t: None)
    run_dir = report_root / datetime.now().strftime("run-%Y%m%d-%H%M%S")
    run_dir.mkdir(parents=True, exist_ok=True)
    backup_dir = run_dir / "backup" if backup else None
    entries = dict(lib.bin)
    done: list[dict[str, str]] = []
    progress(0, 1)
    for ch in changes:
        g = ch.game
        if ch.action == "remove":
            entries.pop(g.hash, None)
        else:
            entries[g.hash] = ch.entry  # type: ignore[assignment]
        done.append({"rom": g.rel, "action": ch.action, "cover": g.cover.name if g.cover else "",
                     "format": ch.entry.fmt if ch.entry else ""})
        log(f"{'+' if ch.action == 'add' else '~' if ch.action == 'replace' else '-'} {g.rel}")
    _save_bin(lib, entries, backup_dir)
    progress(1, 1)
    report = {
        "tool": "SNES Cover Tools",
        "engine": ENGINE_VERSION,
        "root": str(lib.root),
        "file": str(lib.bin_path) if lib.bin_path else None,
        "covers": len(lib.bin),
        "added": sum(1 for d in done if d["action"] == "add"),
        "replaced": sum(1 for d in done if d["action"] == "replace"),
        "removed": sum(1 for d in done if d["action"] == "remove"),
        "backup_dir": str(backup_dir) if backup_dir and backup_dir.exists() else None,
        "done": done,
        "failures": [],
    }
    (run_dir / "write-report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    report["run_dir"] = str(run_dir)
    return report


def delete_covers(lib: Library, hashes: list[int] | None, report_root: Path, backup: bool = True, tag: str = "delete") -> dict:
    """Tira estas capas do COVERS.BIN (None = todas). Com `backup`, o arquivo antigo fica na pasta de relatorio."""
    backup_dir = report_root / datetime.now().strftime(f"{tag}-%Y%m%d-%H%M%S") / "backup" if backup else None
    entries = {} if hashes is None else {h: e for h, e in lib.bin.items() if h not in set(hashes)}
    n = len(lib.bin) - len(entries)
    _save_bin(lib, entries, backup_dir)
    return {"deleted": n, "errors": [], "backup_dir": str(backup_dir) if backup_dir and backup_dir.exists() else None}


# ---------------------------------------------------------------------------
# Organizar jogos em subpastas por letra


ORGANIZE_MODES = ("letter", "pair")
DIGITS_GROUP = "0-9"


def first_letter(name: str) -> str:
    """Primeira letra ou numero do nome, sem acento ("Éxito" -> "E"); "" se nao tiver."""
    for ch in name:
        base = unicodedata.normalize("NFKD", ch)[:1].upper()
        if base.isascii() and base.isalnum():
            return base
    return ""


def organize_group(name: str, mode: str) -> str:
    """Subpasta do jogo: "A", "B"... (mode "letter") ou "A-B", "C-D"... (mode "pair").
    Numeros e simbolos vao para "0-9"."""
    c = first_letter(name)
    if not c.isalpha():
        return DIGITS_GROUP
    if mode == "pair":
        i = (ord(c) - ord("A")) // 2 * 2
        a, b = chr(ord("A") + i), chr(min(ord("Z"), ord("A") + i + 1))
        return f"{a}-{b}"
    return c


@dataclass
class Move:
    game: Game
    group: str
    error: str = ""  # motivo para nao mover (nome repetido na pasta de destino)
    extras: list[Path] = field(default_factory=list)  # saves do jogo (.srm, .sav), que vao junto


def _saves(game: Game) -> list[Path]:
    out = []
    for ext in SAVE_EXTS:
        for cand in (game.rom.with_suffix(ext), game.rom.with_suffix(ext.upper())):
            if cand.is_file() and cand not in out:
                out.append(cand)
    return out


def plan_organize(lib: Library, folder: Folder, mode: str) -> list[Move]:
    """Para onde vai cada jogo que esta direto nesta pasta. Nao mexe em nada."""
    games = sorted((g for g in lib.games if g.folder is folder), key=lambda g: g.rom.name.casefold())
    moves = []
    for g in games:
        group = organize_group(g.stem, mode)
        dest_dir = folder.path / group
        extras = _saves(g)
        error = ""
        if (dest_dir / g.rom.name).exists():
            error = "rom"
        elif any((dest_dir / p.name).exists() for p in extras):
            error = "save"
        moves.append(Move(g, group, error, extras))
    return moves


def apply_organize(lib: Library, folder: Folder, moves: list[Move], report_root: Path, map_path: Path | None,
                   progress: Progress | None = None, log: Log | None = None) -> dict:
    """Cria as subpastas e move cada ROM (e os saves dela) para la. A capa acompanha
    sozinha: ela e achada pelo nome do arquivo, nao pela pasta."""
    progress = progress or (lambda *_a: None)
    log = log or (lambda _t: None)
    todo = [m for m in moves if not m.error]
    done: list[dict[str, str]] = []
    failures: list[dict[str, str]] = [{"rom": m.game.rel, "error": m.error} for m in moves if m.error]
    progress(0, len(todo))
    for group in sorted({m.group for m in todo}):
        (folder.path / group).mkdir(exist_ok=True)
    for i, m in enumerate(sorted(todo, key=lambda m: (m.group, m.game.rom.name.casefold())), start=1):
        g = m.game
        dest_dir = folder.path / m.group
        try:
            os.rename(g.rom, dest_dir / g.rom.name)  # rename nao sobrescreve: falha se ja existir
            moved = []
            try:
                for p in m.extras:
                    os.rename(p, dest_dir / p.name)
                    moved.append(p)
            except OSError:
                for p in moved:  # desfaz: o jogo fica onde estava, com os saves
                    os.rename(dest_dir / p.name, p)
                os.rename(dest_dir / g.rom.name, g.rom)
                raise
            new_rel = f"{folder.rel}/{m.group}/{g.rom.name}" if folder.rel else f"{m.group}/{g.rom.name}"
            if g.rel.upper() in lib.manual:  # a capa escolhida a mao acompanha o jogo
                lib.manual[new_rel.upper()] = lib.manual.pop(g.rel.upper())
            done.append({"from": g.rel, "to": new_rel, "saves": ", ".join(p.name for p in m.extras)})
            log(f"{g.rel}  →  {m.group}/")
            g.rom, g.rel = dest_dir / g.rom.name, new_rel
        except OSError as exc:
            failures.append({"rom": g.rel, "error": str(exc)})
            log(f"ERRO {g.rel}: {exc}")
        progress(i, len(todo))
    if map_path is not None and done:
        _save_manual(lib, map_path)
    run_dir = report_root / datetime.now().strftime("organize-%Y%m%d-%H%M%S")
    run_dir.mkdir(parents=True, exist_ok=True)
    report = {"tool": "SNES Cover Tools", "root": str(lib.root), "folder": folder.rel, "moved": done, "failures": failures}
    (run_dir / "organize-report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    report["run_dir"] = str(run_dir)
    return report


# ---------------------------------------------------------------------------
# Ordem alfabetica no cartao
#
# O console le os itens da pasta na ordem em que estao gravados (FAT, no maximo 200)
# e ordena com um Shell sort incompleto que compara so as 2 primeiras letras do nome
# (maiusculas = minusculas); depois passa as pastas para cima, sem mudar a ordem entre
# elas. Nomes com o mesmo comeco ficam na ordem que o algoritmo deixar: por isso a ordem
# de gravacao e calculada simulando o algoritmo do console (`console_order`, conferido
# no emulador com a firmware de capas), para a lista sair em ordem alfabetica completa,
# com as pastas primeiro.
#
# Para gravar nessa ordem, sem mexer direto no disco, so movendo dentro do cartao:
#   - subpasta: cria uma pasta nova ao lado ("Nome.snes-sort"), move os itens para
#     ela ja em ordem, apaga a pasta antiga (vazia) e da o nome antigo a nova. Pasta
#     nova nao tem buracos de arquivos apagados, entao o Windows grava cada item logo
#     depois do anterior. A pasta de cima muda de ordem: por isso as pastas sao
#     ordenadas da mais funda para a raiz.
#   - raiz (nao pode ser trocada): tira tudo para uma pasta temporaria e devolve em
#     ordem. Pastas do sistema que nao podem ser movidas (System Volume Information)
#     ficam onde estao, e a ordem dos outros itens e calculada em volta delas.

SORT_SUFFIX = ".snes-sort"
SORT_ORIGIN = "origin.txt"
SORT_ITEMS = "items"

Item = tuple[str, bool]  # (nome, e pasta)


def filesystem(path: Path) -> str:
    """Sistema de arquivos do volume ("FAT32", "exFAT", "NTFS"...), ou "" se nao souber."""
    try:
        import ctypes
        name = ctypes.create_unicode_buffer(64)
        anchor = Path(path).anchor or str(path)
        if not ctypes.windll.kernel32.GetVolumeInformationW(ctypes.c_wchar_p(anchor), None, 0, None, None, None, name, 64):
            return ""
        return name.value
    except Exception:  # noqa: BLE001
        return ""


def can_sort(path: Path | None) -> bool:
    return path is not None and filesystem(path).upper() in ("FAT", "FAT12", "FAT16", "FAT32")


def console_key(name: str) -> int:
    """O que o console compara: as 2 primeiras letras, com o bit 5 ligado (a-z = A-Z)."""
    b = [ord(c) & 0xFF for c in name[:2]] + [0, 0]
    return ((b[0] | 0x20) << 8) | (b[1] | 0x20)


def sort_key(name: str, is_dir: bool) -> tuple:
    """Ordem alfabetica: pelas 2 primeiras letras (como o console) e depois pelo nome
    todo, sem a extensao ("Jogo" antes de "Jogo 2")."""
    stem, ext = (name, "") if is_dir else os.path.splitext(name)
    return (console_key(name), stem.casefold(), ext.casefold(), name)


def _key_pass(keys: list[int]) -> list[int]:
    """A primeira parte da ordenacao do console ($81:D20F), igual a ele, com os defeitos."""
    a = list(range(len(keys)))
    n = len(a)
    gap = n >> 1
    while gap > 0:
        limit = n - gap
        while True:
            last = 0
            for i in range(max(0, limit)):
                if keys[a[i]] > keys[a[i + gap]]:
                    a[i], a[i + gap] = a[i + gap], a[i]
                    last = i
            limit = last - gap
            if last == 0:
                break
        gap //= 2
    return a


def console_order(items: list[Item]) -> list[int]:
    """Em que ordem o console mostra estes itens (dados na ordem gravada): indices."""
    items = items[:MAX_ENTRIES_DIR]
    a = _key_pass([console_key(n) for n, _d in items])
    j = 1
    while j < len(a):  # pastas para cima, sem mudar a ordem entre elas
        if items[a[j]][1] and not items[a[j - 1]][1]:
            a[j], a[j - 1] = a[j - 1], a[j]
            if j > 1:
                j -= 1
        else:
            j += 1
    return a


def wanted_display(items: list[Item]) -> list[Item]:
    """A lista em ordem alfabetica, pastas primeiro."""
    return sorted((it for it in items if it[1]), key=lambda it: sort_key(*it)) + \
        sorted((it for it in items if not it[1]), key=lambda it: sort_key(*it))


def shows_in_order(items: list[Item]) -> bool:
    """O console mostra estes itens (na ordem gravada) em ordem alfabetica?"""
    items = items[:MAX_ENTRIES_DIR]
    return [items[i] for i in console_order(items)] == wanted_display(items)


def _build(rest: list[Item], fixed: dict[int, Item]) -> list[Item]:
    total = len(rest) + len(fixed)
    it = iter(rest)
    phys: list[Item] = [fixed[i] if i in fixed else next(it) for i in range(total)]
    out = _key_pass([console_key(n) for n, _d in phys])
    seen = {p: o for o, p in enumerate(out)}
    # Itens com as mesmas 2 letras podem trocar de lugar entre si sem mudar o resto:
    # o primeiro em ordem alfabetica vai para a posicao que o console mostra primeiro.
    groups: dict[int, list[int]] = {}
    for i, (n, _d) in enumerate(phys):
        if i not in fixed:
            groups.setdefault(console_key(n), []).append(i)
    result = list(phys)
    for slots in groups.values():
        names = sorted((phys[i] for i in slots), key=lambda it: sort_key(*it))
        for i, item in zip(sorted(slots, key=lambda i: seen[i]), names):
            result[i] = item
    return result


def _score(plan: list[Item], wanted: list[Item]) -> int:
    plan = plan[:MAX_ENTRIES_DIR]
    return sum(1 for i, w in zip(console_order(plan), wanted) if plan[i] == w)


def plan_order(items: list[Item], fixed: dict[int, Item] | None = None) -> list[Item]:
    """Ordem de gravacao para o console mostrar `items` em ordem alfabetica. `fixed`:
    itens que nao saem do lugar (posicao na pasta -> item)."""
    fixed = dict(fixed or {})
    rest = sorted(items, key=lambda it: sort_key(*it))
    best = _build(rest, fixed)
    if not fixed or shows_in_order(best):
        return best
    # Um item fixo no meio da lista pode atrapalhar a ordenacao do console: procura
    # trocando vizinhos de lugar ate o console mostrar tudo em ordem (ou o melhor possivel).
    import random
    rnd = random.Random(len(items))
    wanted = wanted_display(best[:MAX_ENTRIES_DIR])
    best_score = _score(best, wanted)
    for _ in range(1500):
        cand = list(rest)
        i = rnd.randrange(len(cand) - 1) if len(cand) > 1 else 0
        if len(cand) < 2 or console_key(cand[i][0]) == console_key(cand[i + 1][0]):
            continue
        cand[i], cand[i + 1] = cand[i + 1], cand[i]
        plan = _build(cand, fixed)
        score = _score(plan, wanted)
        if score >= best_score:
            rest, best, best_score = cand, plan, score
            if score == len(wanted):
                break
    return best


def _raw_entries(folder: Path) -> list[Item]:
    out = []
    for e in os.scandir(folder):
        if e.name.lower().endswith(SORT_SUFFIX):
            continue
        try:
            out.append((e.name, e.is_dir(follow_symlinks=False)))
        except OSError:
            continue
    return out


def in_order(folder: Path) -> bool:
    try:
        return shows_in_order(_raw_entries(folder))
    except OSError:
        return True


def _sort_candidates(lib: Library) -> list[Path]:
    """Pastas que o console mostra com jogos (as que tem ROMs e as de cima), da mais funda para a raiz."""
    if lib.root is None:
        return []
    wanted: set[str] = set()
    for f in lib.folders.values():
        if f.games:
            parts = f.rel.split("/") if f.rel else []
            for i in range(len(parts) + 1):
                wanted.add("/".join(parts[:i]))
    out = [lib.folders[rel].path for rel in wanted if rel in lib.folders]
    out.sort(key=lambda p: (-len(p.parts), str(p).casefold()))
    return out


def folders_to_sort(lib: Library) -> list[Path]:
    return [p for p in _sort_candidates(lib) if not in_order(p)]


def _move_all(src: Path, dest: Path, log: Log, order: list[str] | None = None) -> list[str]:
    """Move os itens de `src` para `dest`, na ordem dada (ou alfabetica). Nao sobrescreve nada."""
    errors = []
    names = [n for n, _d in _raw_entries(src)]
    if order is not None:
        first = [n for n in order if n in set(names)]
        names = first + [n for n in names if n not in set(first)]
    else:
        names = [n for n, _d in plan_order(_raw_entries(src))]
    for name in names:
        try:
            os.rename(src / name, dest / name)
        except OSError as exc:
            errors.append(f"{src / name}: {exc}")
            log(f"ERRO {src / name}: {exc}")
    return errors


def _root_tmp(vol: Path) -> tuple[Path, Path]:
    return vol / ("SNES-SORT" + SORT_SUFFIX), vol / ("SNES-SORT1" + SORT_SUFFIX)


def pending_sort(root: Path | None) -> list[Path]:
    """Pastas de uma ordenacao que nao terminou (cartao tirado no meio)."""
    if root is None or not root.is_dir():
        return []
    found = [p for p in _root_tmp(Path(root.anchor)) if p.is_dir()]
    for dirpath, dirnames, _files in os.walk(root):
        for d in list(dirnames):
            if d.lower().endswith(SORT_SUFFIX):
                p = Path(dirpath) / d
                if p not in found:
                    found.append(p)
                dirnames.remove(d)
            elif d.lower() in SKIP_DIRS:
                dirnames.remove(d)
    return found


def recover_sort(root: Path, log: Log | None = None) -> list[str]:
    """Termina uma ordenacao interrompida: tudo volta para a pasta de origem."""
    log = log or (lambda _t: None)
    vol = Path(root.anchor)
    errors: list[str] = []
    tmp, tmp1 = _root_tmp(vol)
    for p in pending_sort(root):
        if p == tmp1:  # parou antes de virar SNES-SORT.snes-sort\items: tudo era da raiz
            errs = _move_all(p, vol, log)
        elif p == tmp:
            items = p / SORT_ITEMS
            errs = _move_all(items, vol, log) if items.is_dir() else []
            if not errs:
                (p / SORT_ORIGIN).unlink(missing_ok=True)
                if items.is_dir():
                    items.rmdir()
        else:
            target = p.with_name(p.name[: -len(SORT_SUFFIX)])
            if target.exists():
                errs = _move_all(p, target, log)
            else:  # parou entre apagar a pasta antiga e renomear a nova
                os.rename(p, target)
                errs = []
                p = None  # type: ignore[assignment]
        errors += errs
        if not errs and p is not None:
            try:
                p.rmdir()
            except OSError as exc:
                errors.append(f"{p}: {exc}")
    return errors


def sort_folder(folder: Path, log: Log | None = None) -> bool:
    """Deixa os itens desta pasta na ordem certa no cartao. True se o console vai mostrar em ordem."""
    log = log or (lambda _t: None)
    vol = Path(folder.anchor)
    if folder.resolve() == vol.resolve():
        stuck: set[str] = set()
        _sort_root(vol, log, None, stuck)
        for _ in range(2):  # itens que nao saem do lugar: calcula a ordem em volta deles e tenta de novo
            items = _raw_entries(vol)
            if shows_in_order(items) or not stuck:
                break
            fixed = {i: it for i, it in enumerate(items) if it[0] in stuck}
            plan = [n for n, _d in plan_order([it for it in items if it[0] not in stuck], fixed) if n not in stuck]
            _sort_root(vol, log, plan, stuck)
    else:
        new = folder.with_name(folder.name + SORT_SUFFIX)
        new.mkdir()
        try:
            for name, _d in plan_order(_raw_entries(folder)):
                os.rename(folder / name, new / name)
        except OSError:
            _move_all(new, folder, log)
            new.rmdir()
            raise
        if any(os.scandir(folder)):  # sobrou algo que nao pode ser movido: volta tudo
            _move_all(new, folder, log)
            new.rmdir()
            return in_order(folder)
        folder.rmdir()
        os.rename(new, folder)
    return in_order(folder)


def _sort_root(vol: Path, log: Log, order: list[str] | None, stuck: set[str]) -> None:
    # A pasta temporaria e criada depois de tirar tudo, no primeiro espaco livre,
    # e os itens voltam depois dela. Pastas do sistema que o Windows nao deixa mover
    # (System Volume Information) ficam onde estao e vao para `stuck`.
    tmp, tmp1 = _root_tmp(vol)
    tmp1.mkdir()
    try:
        for name, _d in _raw_entries(vol):
            if vol / name == tmp1 or name in stuck:
                continue
            try:
                os.rename(vol / name, tmp1 / name)
            except PermissionError:
                if name.lower() not in SKIP_DIRS:
                    raise
                stuck.add(name)
                log(f"! {vol / name}")
        tmp.mkdir()
        (tmp / SORT_ORIGIN).write_text("", encoding="utf-8")
        os.rename(tmp1, tmp / SORT_ITEMS)
    except OSError:
        errors = recover_sort(vol, log)
        if errors:
            raise RuntimeError("; ".join(errors))
        raise
    errors = _move_all(tmp / SORT_ITEMS, vol, log, order)
    if errors:
        raise RuntimeError("; ".join(errors))
    (tmp / SORT_ORIGIN).unlink()
    (tmp / SORT_ITEMS).rmdir()
    tmp.rmdir()


def sort_card(lib: Library, progress: Progress | None = None, log: Log | None = None) -> dict:
    """Ordena as pastas fora de ordem. Devolve {"sorted": [...], "still": [...], "errors": [...]}."""
    progress = progress or (lambda *_a: None)
    log = log or (lambda _t: None)
    report: dict[str, list] = {"sorted": [], "still": [], "errors": []}
    if lib.root is None:
        return report
    if pending_sort(lib.root):
        report["errors"] += recover_sort(lib.root, log)
        if report["errors"]:
            return report
    todo = _sort_candidates(lib)
    progress(0, len(todo))
    for i, path in enumerate(todo, start=1):
        if not in_order(path):  # conferido agora: ordenar uma subpasta muda a ordem da pasta de cima
            try:
                ok = sort_folder(path, log)
                (report["sorted"] if ok else report["still"]).append(path)
                log(f"{'↕' if ok else '!'} {path}")
            except Exception as exc:  # noqa: BLE001
                report["errors"].append(f"{path}: {exc}")
                log(f"ERRO {path}: {exc}")
                break  # o cartao pode ter saido: para aqui
        progress(i, len(todo))
    return report


__all__ = ["BIN_DIR", "BIN_NAME", "MAP_FILE_NAME", "MAX_COVERS", "MAX_ENTRIES_DIR", "ROM_EXTS", "STYLE_FILE_NAME",
           "BinWarning", "Change", "ConvertCache", "Folder", "Game", "Library", "Move", "ORGANIZE_MODES", "Style",
           "app_data_dir", "apply_organize", "apply_write", "build_library", "can_sort", "clear_manual", "console_key",
           "console_order", "delete_covers", "filesystem", "find_bin", "folder_entries", "folders_to_sort", "has_style", "in_order",
           "load_bin", "looks_like_everdrive", "organize_group", "pending_sort", "plan_order", "plan_organize", "prepare_write",
           "read_sd_cover", "read_styles", "recover_sort", "rematch", "save_style", "scan_card", "scan_images",
           "sd_format", "set_manual", "shows_in_order", "sort_card", "sort_folder", "sort_key", "style_dict", "style_for",
           "suggest_covers"]
