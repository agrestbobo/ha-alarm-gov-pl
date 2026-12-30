"""Stan integracji dla administratora: zajęte miejsce, czas pracy i czas uruchamiania.

Ten sam plik jest w integracjach „Ostrzeżenia dla Polski” i „Mesh Radio Chat + Bot”.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Coroutine, Generator
import functools
import logging
import math
from pathlib import Path
import re
import time
import types
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import DOMAIN, VERSION

_ASK = 12 * 3600  # sekund


class Meter:
    """Liczy, ile czasu integracja naprawdę pracowała, bez czekania na sieć i dysk."""

    def __init__(self) -> None:
        """Zacznij od startu Home Assistanta."""
        self.began = time.monotonic()
        self.work = 0.0
        self._inside = False
        self._first: float | None = None
        self._last: float | None = None

    def _call[**P, R](self, function: Callable[P, R], *args: Any) -> R:
        # Zagnieżdżone wywołanie jest już policzone
        if self._inside:
            return function(*args)
        self._inside, start = True, time.perf_counter()
        try:
            return function(*args)
        finally:
            self._inside = False
            self.work += time.perf_counter() - start

    def step[**P, R](self, function: Callable[P, R]) -> Callable[P, R]:
        """Licz zwykłą funkcję."""

        @functools.wraps(function)
        def run(*args: Any, **kwargs: Any) -> R:
            return self._call(functools.partial(function, *args, **kwargs))

        return run

    def task[**P, R](
        self, function: Callable[P, Coroutine[Any, Any, R]]
    ) -> Callable[P, Coroutine[Any, Any, R]]:
        """Licz funkcję asynchroniczną, ale tylko wtedy, gdy coś robi."""

        @functools.wraps(function)
        async def run(*args: Any, **kwargs: Any) -> R:
            return await self.run(function(*args, **kwargs))

        return run

    @types.coroutine
    def run(self, job: Coroutine[Any, Any, Any]) -> Generator[Any, Any, Any]:
        """Wykonuj zadanie kawałkami, od jednego czekania do drugiego."""
        action, value = job.send, None
        while True:
            try:
                waiting = self._call(action, value)
            except StopIteration as done:
                return done.value
            try:
                action, value = job.send, (yield waiting)
            except GeneratorExit:
                job.close()
                raise
            except BaseException as err:  # noqa: BLE001 - przekazujemy dalej, także anulowanie
                action, value = job.throw, err

    def aside[R](self, function: Callable[..., R], *args: Any) -> R:
        """Licz pracę w osobnym wątku."""
        start = time.perf_counter()
        try:
            return function(*args)
        finally:
            self.work += time.perf_counter() - start

    async def setup(self, hass: HomeAssistant, job: Awaitable[None]) -> None:
        """Zmierz uruchamianie. Późniejsze przeładowanie się nie liczy."""
        start, booting = time.monotonic(), hass.state.value != "RUNNING"
        await job
        if booting:
            self._first = start if self._first is None else min(self._first, start)
            self._last = time.monotonic()

    @property
    def boot(self) -> float | None:
        """Od początku uruchamiania pierwszej części do końca ostatniej."""
        if self._first is None or self._last is None:
            return None
        return self._last - self._first


METER = Meter()


def _size(files: list[Path]) -> int:
    total = 0
    for file in files:
        try:
            total += file.stat().st_size
        except OSError:  # właśnie zapisywany albo usunięty
            continue
    return total


async def async_downloads(hass: HomeAssistant) -> int | None:
    """Ile razy pobrano z GitHuba plik zainstalowanej wersji. Pyta najwyżej raz na 12 godzin."""
    kept = hass.data.setdefault(f"{DOMAIN}_downloads", {})
    if time.monotonic() - kept.get("at", -math.inf) < _ASK:
        return kept["count"]
    # Dopiero tutaj, bo testy bez Home Assistanta nie mają tego modułu
    from homeassistant.loader import async_get_integration

    count = None
    try:
        integration = await async_get_integration(hass, DOMAIN)
        found = re.fullmatch(r"https://github\.com/([\w-]+/[\w-]+)/?", integration.documentation or "")
        if found:
            async with asyncio.timeout(8):
                answer = await async_get_clientsession(hass).get(
                    f"https://api.github.com/repos/{found[1]}/releases/tags/{VERSION}"
                )
                if answer.status == 200:
                    count = sum(int(item["download_count"]) for item in (await answer.json())["assets"])
    except Exception as err:  # noqa: BLE001 - to tylko ciekawostka, stan ma się pokazać i bez niej
        logging.getLogger(__name__).debug("Liczba pobrań: %s", err)
    kept.update(at=time.monotonic(), count=count)
    return count


async def async_usage(hass: HomeAssistant) -> dict[str, Any]:
    """Wspólna część stanu. Rozmiary liczymy dopiero na życzenie."""

    def sizes() -> tuple[int, int]:
        here = Path(__file__).parent
        files = [file for file in here.rglob("*") if file.is_file()]
        return _size(files), _size(
            list(Path(hass.config.path(".storage")).glob(f"{DOMAIN}*"))
        )

    files, data = await hass.async_add_executor_job(sizes)
    return {
        "version": VERSION,
        "downloads": await async_downloads(hass),
        "files": files,
        "data": data,
        "uptime": time.monotonic() - METER.began,
        "work": METER.work,
        "boot": METER.boot,
    }
