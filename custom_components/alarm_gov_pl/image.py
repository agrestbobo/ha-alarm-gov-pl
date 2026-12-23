"""Obraz ostrzeżenia dla ekranów z Google Cast (np. Nest Hub)."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from .logic import text_color

_FONT = Path(__file__).parent / "plansza.ttf"
_SIZE = 1000
_MARGIN = 60
_NAMES = {"P1": "ALARM", "P2": "OSTRZEŻENIE", "P3": "UWAGA", "P4": "INFORMACJA"}


def _wrap(text: str, font: ImageFont.FreeTypeFont, width: int) -> list[str]:
    lines = [""]
    for word in text.split():
        candidate = f"{lines[-1]} {word}".strip()
        if font.getlength(candidate) <= width or not lines[-1]:
            lines[-1] = candidate
        else:
            lines.append(word)
    return lines


def _fit(
    text: str, width: int, height: int, start: int, smallest: int
) -> tuple[ImageFont.FreeTypeFont, list[str]]:
    """Największa czcionka, przy której tekst się mieści. W ostateczności skraca."""
    size = start
    while True:
        font = ImageFont.truetype(str(_FONT), size)
        lines = _wrap(text, font, width)
        room = max(1, int(height // (size * 1.25)))
        fits = len(lines) <= room and all(font.getlength(i) <= width for i in lines)
        if fits or size <= smallest:
            if len(lines) > room:
                lines = [*lines[: room - 1], f"{lines[room - 1]} …"]
            return font, lines
        size -= 4


def render(alert: dict[str, Any]) -> bytes:
    """Narysuj planszę. Wywoływać poza pętlą zdarzeń."""
    background = alert["color"]
    ink = text_color(background)
    image = Image.new("RGB", (_SIZE, _SIZE), background)
    draw = ImageDraw.Draw(image)
    width = _SIZE - 2 * _MARGIN
    label = (
        "PRÓBA" if alert.get("test") else "ĆWICZENIE" if alert.get("exercise") else ""
    )
    level = alert.get("priority") or ""
    blocks = [
        (label, 110, 90),
        (f"{level} {_NAMES.get(level, 'ALARM')}".strip(), 150, 120),
        (str(alert.get("headline") or "").removeprefix("TEST: "), 400, 100),
        (str(alert.get("area") or ""), 200, 56),
    ]
    top = _MARGIN
    for text, height, start in blocks:
        if not text:
            continue
        font, lines = _fit(text, width, height, start, 36)
        for line in lines:
            draw.text((_MARGIN, top), line, font=font, fill=ink)
            top += int(font.size * 1.25)
        top += 24
    buffer = BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()
