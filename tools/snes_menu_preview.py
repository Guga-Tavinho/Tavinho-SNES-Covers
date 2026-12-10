"""Simulacao da tela do navegador do Super EverDrive (SNES) com a firmware de capas:
lista de 24 itens a esquerda (13 letras), capa a direita, numero da pagina no
canto e a barra cinza com o nome completo do item selecionado.

Fonte e cores tiradas do OS do console (fonte 2bpp do banco $85, 128 caracteres
a partir do codigo $20, em font_snes.bin).
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

import snes_cov

SCREEN_W, SCREEN_H = 256, 224
ROWS = 24
NAME_COLS = 13
BAR_LETTERS = 30  # letras por linha da barra (2 linhas: ate 60)

WHITE = (255, 255, 255)
FILE = (115, 115, 115)
FOLDER = (140, 140, 0)
BAR = (99, 99, 99)


def _load_font() -> dict[int, list[list[int]]]:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    try:
        data = (base / "font_snes.bin").read_bytes()
    except OSError:
        data = bytes(2048)
    font = {}
    for i in range(128):
        t = data[i * 16:(i + 1) * 16]
        font[0x20 + i] = [[((t[y * 2] >> (7 - x)) & 1) | (((t[y * 2 + 1] >> (7 - x)) & 1) << 1) for x in range(8)] for y in range(8)]
    return font


_FONT = _load_font()


def _text(px, col: int, row: int, text: str, color) -> None:
    for k, ch in enumerate(text):
        g = _FONT.get(ord(ch)) if ord(ch) < 0xA0 else None
        if not g:
            continue
        for y in range(8):
            for x in range(8):
                if g[y][x]:
                    xx, yy = (col + k) * 8 + x, row * 8 + y
                    if 0 <= xx < SCREEN_W and 0 <= yy < SCREEN_H:
                        px[xx, yy] = color


def render_menu(entries: list[tuple[str, bool]], index: int, cover: Image.Image | None, fmt: str = "h") -> Image.Image:
    """entries: (nome, e_pasta) na ordem em que o console lista; index: item selecionado."""
    img = Image.new("RGB", (SCREEN_W, SCREEN_H), (0, 0, 0))
    px = img.load()
    index = max(0, min(index, len(entries) - 1)) if entries else 0
    first = (index // ROWS) * ROWS
    for i, (name, is_dir) in enumerate(entries[first:first + ROWS]):
        color = WHITE if first + i == index else (FOLDER if is_dir else FILE)
        _text(px, 1, 1 + i, name[:NAME_COLS], color)
    _text(px, 23, 25, "page: %d" % (first // ROWS + 1), WHITE)
    for y in range(26 * 8, 28 * 8):
        for x in range(SCREEN_W):
            px[x, y] = BAR
    if entries:
        name = "".join(c if 0x20 <= ord(c) < 0x80 else " " for c in entries[index][0])[:2 * BAR_LETTERS]
        _text(px, 1, 26, name[:BAR_LETTERS], WHITE)
        _text(px, 1, 27, name[BAR_LETTERS:], WHITE)
    if cover is not None:
        w, h, x0, y0, _c = snes_cov.FORMATS[fmt]
        img.paste(cover.convert("RGB").crop((0, 0, min(cover.width, w), min(cover.height, h))), (x0, y0))
    return img


__all__ = ["render_menu"]
