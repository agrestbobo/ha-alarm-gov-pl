"""W którym powiecie leży dany punkt. Granice są w paczce, nic nie wychodzi do internetu."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

FILE = Path(__file__).parent / "frontend/powiaty.json"


def _inside(x: float, y: float, ring: list[int]) -> bool:
    hit = False
    ax, ay = ring[-2], ring[-1]
    for i in range(0, len(ring), 2):
        bx, by = ring[i], ring[i + 1]
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
            hit = not hit
        ax, ay = bx, by
    return hit


class Places:
    """Powiaty jako wielokąty."""

    def __init__(self, data: dict[str, Any]) -> None:
        """Przygotuj też prostokąty, żeby nie sprawdzać za każdym razem całej Polski."""
        self._projection = data["projekcja"]
        self._shapes = {}
        for code, (name, _x, _y, rings) in data["powiaty"].items():
            xs = [value for ring in rings for value in ring[::2]]
            ys = [value for ring in rings for value in ring[1::2]]
            box = (min(xs), min(ys), max(xs), max(ys))
            self._shapes[code] = (name, box, rings)

    @classmethod
    def load(cls) -> Places:
        """Wczytaj z paczki. Czyta plik, więc poza pętlą zdarzeń."""
        return cls(json.loads(FILE.read_text(encoding="utf-8")))

    def county(self, latitude: float, longitude: float) -> str | None:
        """Kod TERYT powiatu albo None poza Polską."""
        west, north, across, down = self._projection
        x, y = (longitude - west) * across * 10, (north - latitude) * down * 10
        for code, (_, (left, top, right, bottom), rings) in self._shapes.items():
            if (
                left <= x <= right
                and top <= y <= bottom
                and sum(_inside(x, y, ring) for ring in rings) % 2
            ):
                return code
        return None

    def name(self, code: str) -> str:
        """Nazwa do powiadomienia: „powiat bocheński” albo samo miasto."""
        name = self._shapes[code][0]
        return name if name[0].isupper() else f"powiat {name}"
