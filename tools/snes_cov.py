"""Capas do SNES (firmware de capas do Super EverDrive): conversao, ajuste de cada
capa e o arquivo SEVD/COVERS.BIN.

Formato do COVERS.BIN v2 (lido pela firmware os-capas-v3 ou mais nova), little-endian,
setores de 512 bytes:
  setor 0: "SNESCOV2", u16 capas, u16 setores de indice, u16 setores por capa,
           geometria do formato 0 (bytes 14-19) e do formato 1 (bytes 20-25):
           u8 largura/16, u8 altura/16, u8 x, u8 y, u16 bytes de tiles;
  setores 1..: indice ordenado por hash: u32 hash, u16 capa, u8 formato, u8 0;
  depois: capa k no setor 1 + setores_de_indice + k * setores_por_capa:
          tiles 4bpp (16 tiles por linha) | paletas (256 B) | paleta de cada bloco 16x16.
Formato 0 = horizontal 128x96 em (120, 24); formato 1 = vertical 96x128 em (136, 24).
A capa de um jogo e achada pelo hash do nome do arquivo da ROM (sem a pasta):
djb2 de 32 bits dos ate 80 primeiros caracteres, com a-z virando A-Z.
"""

from __future__ import annotations

import hashlib
import os
import pickle
import struct
import threading
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

import cover_conv

ENGINE_VERSION = "snescov2-v1"
MAGIC_V1, MAGIC_V2 = b"SNESCOV1", b"SNESCOV2"
SECTOR = 512
MAX_NAME = 80
MAX_COVERS = 4000
MAX_SECTORS = 65535

# formato -> (largura, altura, x, y, codigo no COVERS.BIN)
FORMATS = {"h": (128, 96, 120, 24, 0), "v": (96, 128, 136, 24, 1)}
CODE_FORMAT = {0: "h", 1: "v"}
FITS = ("crop", "stretch", "fit", "manual")  # recortar o centro, esticar, caber (bordas pretas), quadro escolhido
SHARP_DEFAULT = 70  # % da mascara de nitidez (0 = sem nitidez)
SHARP_MIN, SHARP_MAX = 10, 200

Box = tuple  # (esquerda, topo, direita, base), fracoes da imagem; podem passar de 0..1 (sobra preta)


def tile_bytes(fmt: str) -> int:
    w, h, *_ = FORMATS[fmt]
    return (h // 8) * 16 * 32


def blob_len(fmt: str) -> int:
    w, h, *_ = FORMATS[fmt]
    return tile_bytes(fmt) + 256 + (w // 16) * (h // 16)


def blob_sectors(fmt: str) -> int:
    return (blob_len(fmt) + SECTOR - 1) // SECTOR


# ---------------------------------------------------------------------------
# Nomes


def os_name_bytes(filename: str) -> bytes:
    """O nome como o console guarda: byte baixo de cada caractere, ate 80."""
    return bytes(ord(c) & 0xFF for c in filename)[:MAX_NAME]


def name_hash(filename: str) -> int:
    h = 5381
    for c in os_name_bytes(filename):
        if 0x61 <= c <= 0x7A:
            c -= 0x20
        h = (h * 33 + c) & 0xFFFFFFFF
    return h


def same_name(a: str, b: str) -> bool:
    """Dois nomes que o console trata como o mesmo jogo."""
    return os_name_bytes(a).upper() == os_name_bytes(b).upper()


# ---------------------------------------------------------------------------
# Ajuste de cada capa


@dataclass(frozen=True)
class Style:
    fmt: str = "h"
    fit: str = "crop"
    box: Box | None = None  # quadro do "manual", no formato `fmt`
    sharp: int = SHARP_DEFAULT

    @property
    def size(self) -> tuple[int, int]:
        w, h, *_ = FORMATS[self.fmt]
        return w, h

    def framing(self) -> str:
        """Enquadramento como o conversor usa."""
        if self.fit == "manual" and self.box:
            return "manual:%.5f,%.5f,%.5f,%.5f" % tuple(self.box)
        return {"stretch": "esticar", "fit": "caber"}.get(self.fit, "recortar")

    def key(self) -> str:
        return f"{self.fmt}|{self.framing()}|{self.sharp}"


def auto_box(width: int, height: int, fmt: str) -> Box:
    """Quadro do 'recortar o centro' (o mesmo que o conversor usa), em fracoes."""
    w, h, *_ = FORMATS[fmt]
    x0, y0, x1, y1 = cover_conv.caixa_recorte(width, height, w, h)
    return (x0 / width, y0 / height, x1 / width, y1 / height)


# ---------------------------------------------------------------------------
# Conversao (com cache em disco)


_locks: dict[str, threading.Lock] = {}
_guard = threading.Lock()


def _lock(key: str) -> threading.Lock:
    with _guard:
        return _locks.setdefault(key, threading.Lock())


def cache_key(image: Path, style: Style) -> str:
    st = image.stat()
    raw = f"{ENGINE_VERSION}|{image.resolve()}|{st.st_size}|{st.st_mtime_ns}|{style.key()}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def convert(image: Path, style: Style, cache_dir: Path | None = None) -> dict:
    """A capa convertida para o SNES: {W, H, idx, pals, assign}."""
    path = None
    if cache_dir is not None:
        key = cache_key(image, style)
        path = cache_dir / (key + ".pkl")
        with _lock(key):
            if path.is_file():
                try:
                    with open(path, "rb") as fh:
                        conv = pickle.load(fh)
                    if conv.get("W") == style.size[0] and conv.get("H") == style.size[1]:
                        return conv
                except Exception:  # noqa: BLE001 - cache estragado: converte de novo
                    pass
    w, h = style.size
    conv = cover_conv.convert(str(image), w, h, nitidez=style.sharp, enquadramento=style.framing())
    conv = {"W": conv["W"], "H": conv["H"], "idx": conv["idx"].astype(np.uint8), "pals": np.asarray(conv["pals"]),
            "assign": np.asarray(conv["assign"], dtype=np.uint8)}
    if path is not None:
        tmp = path.with_name(f"{path.stem}.{os.getpid()}.{threading.get_ident()}.part")
        try:
            cache_dir.mkdir(parents=True, exist_ok=True)
            with open(tmp, "wb") as fh:
                pickle.dump(conv, fh)
            os.replace(tmp, path)
        except OSError:
            try:
                tmp.unlink()
            except OSError:
                pass
    return conv


def encode(conv: dict) -> bytes:
    """Bytes da capa no COVERS.BIN (sem o enchimento do setor)."""
    return cover_conv.encode_tiles(conv) + cover_conv.encode_pals(conv) + bytes(int(p) for p in conv["assign"])


def conv_format(conv: dict) -> str:
    return "h" if (conv["W"], conv["H"]) == FORMATS["h"][:2] else "v"


def blob_task(image: str, style: Style, cache_dir: str | None) -> tuple[str, bytes]:
    """(formato, bytes) da capa; roda tambem nos processos auxiliares."""
    conv = convert(Path(image), style, Path(cache_dir) if cache_dir else None)
    return conv_format(conv), encode(conv)


def _expand(c: int) -> int:
    return (c << 3) | (c >> 2)


def conv_image(conv: dict) -> Image.Image:
    """A capa como o SNES mostra (cores de 15 bits expandidas como no hardware)."""
    pals = conv["pals"]
    colors = np.zeros((8, 16, 3), dtype=np.uint8)
    for j in range(8):
        for k in range(15):
            r, g, b = cover_conv.to555(pals[j][k])
            colors[j, k + 1] = [_expand(int(r)), _expand(int(g)), _expand(int(b))]
    bw = conv["W"] // 16
    pal_px = np.repeat(np.repeat(np.asarray(conv["assign"], dtype=np.int32).reshape(-1, bw), 16, 0), 16, 1)
    return Image.fromarray(colors[pal_px, conv["idx"]])


def decode(blob: bytes, fmt: str) -> Image.Image:
    """Imagem de uma capa do COVERS.BIN."""
    w, h, *_ = FORMATS[fmt]
    tb = tile_bytes(fmt)
    if len(blob) < blob_len(fmt):
        raise ValueError("capa incompleta")
    raw = np.frombuffer(blob[:tb], dtype=np.uint8).reshape(h // 8, 16, 32)
    tiles = raw[:, : w // 8]
    bits = np.unpackbits(tiles[..., None], axis=-1)  # (ty, tx, 32, 8)
    idx = np.zeros((h // 8, w // 8, 8, 8), dtype=np.uint8)
    for plane in range(4):
        rows = [y * 2 + (plane & 1) + (plane >> 1) * 16 for y in range(8)]
        idx |= bits[:, :, rows, :] << plane
    idx = idx.transpose(0, 2, 1, 3).reshape(h, w)
    pal = np.frombuffer(blob[tb:tb + 256], dtype="<u2").reshape(8, 16).astype(np.int32)
    colors = np.stack([_expand_arr(pal & 31), _expand_arr((pal >> 5) & 31), _expand_arr((pal >> 10) & 31)], -1).astype(np.uint8)
    colors[:, 0] = 0
    assign = np.frombuffer(blob[tb + 256:tb + 256 + (w // 16) * (h // 16)], dtype=np.uint8) & 7
    pal_px = np.repeat(np.repeat(assign.reshape(h // 16, w // 16).astype(np.int32), 16, 0), 16, 1)
    return Image.fromarray(colors[pal_px, idx])


def _expand_arr(c: np.ndarray) -> np.ndarray:
    return (c << 3) | (c >> 2)


# ---------------------------------------------------------------------------
# COVERS.BIN


@dataclass
class Entry:
    fmt: str
    blob: bytes


def read_bin(data: bytes) -> dict[int, Entry]:
    """Capas de um COVERS.BIN: hash do nome -> capa."""
    if len(data) < SECTOR or data[:8] not in (MAGIC_V1, MAGIC_V2):
        raise ValueError("COVERS.BIN invalido")
    count, isec, spc = struct.unpack_from("<HHH", data, 8)
    v2 = data[:8] == MAGIC_V2
    if not v2:
        bw, bh = data[14], data[15]
        if (bw * 16, bh * 16) != FORMATS["h"][:2]:
            raise ValueError("COVERS.BIN de formato antigo")
    out: dict[int, Entry] = {}
    for i in range(count):
        off = SECTOR + i * 8
        if off + 8 > len(data):
            raise ValueError("indice incompleto")
        h, k, f, _z = struct.unpack_from("<IHBB", data, off)
        fmt = CODE_FORMAT.get(f if v2 else 0)
        if fmt is None:
            continue
        start = (1 + isec + k * spc) * SECTOR
        blob = data[start:start + blob_len(fmt)]
        if len(blob) < blob_len(fmt):
            raise ValueError("capa incompleta")
        out[h] = Entry(fmt, bytes(blob))
    return out


def limit_for(entries: dict[int, Entry]) -> int:
    """Quantas capas cabem no COVERS.BIN com os formatos usados."""
    spc = max((blob_sectors(e.fmt) for e in entries.values()), default=blob_sectors("h"))
    n = MAX_COVERS
    while n > 0 and 1 + (n * 8 + SECTOR - 1) // SECTOR + n * spc > MAX_SECTORS:
        n -= 1
    return n


def build_bin(entries: dict[int, Entry]) -> bytes:
    if len(entries) > limit_for(entries):
        raise ValueError(f"capas demais ({len(entries)}; maximo {limit_for(entries)})")
    used = {e.fmt for e in entries.values()} or {"h"}
    spc = max(blob_sectors(f) for f in used)
    items = sorted(entries.items())
    count = len(items)
    isec = max(1, (count * 8 + SECTOR - 1) // SECTOR)
    hdr = bytearray(SECTOR)
    hdr[0:8] = MAGIC_V2
    struct.pack_into("<HHH", hdr, 8, count, isec, spc)
    for fmt, off in (("h", 14), ("v", 20)):
        w, h, x, y, _c = FORMATS[fmt]
        struct.pack_into("<BBBBH", hdr, off, w // 16, h // 16, x, y, tile_bytes(fmt))
    index = bytearray(isec * SECTOR)
    data = bytearray()
    for k, (h, e) in enumerate(items):
        if len(e.blob) != blob_len(e.fmt):
            raise ValueError("capa com tamanho errado")
        struct.pack_into("<IHBB", index, k * 8, h, k, FORMATS[e.fmt][4], 0)
        data += e.blob.ljust(spc * SECTOR, b"\0")
    return bytes(hdr) + bytes(index) + bytes(data)


__all__ = ["Entry", "FITS", "FORMATS", "MAX_COVERS", "SHARP_DEFAULT", "Style", "auto_box", "blob_task", "build_bin",
           "conv_image", "convert", "decode", "encode", "limit_for", "name_hash", "read_bin", "same_name"]
