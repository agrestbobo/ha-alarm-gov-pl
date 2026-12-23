"""Czujniki ostrzeżeń."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import AlarmGovPlConfigEntry, AlarmGovPlCoordinator
from .entity import AlarmGovPlEntity
from .logic import LEVELS

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AlarmGovPlConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Dodaj czujniki."""
    coordinator = entry.runtime_data
    async_add_entities(
        [ActiveSensor(coordinator), LevelSensor(coordinator), LatestSensor(coordinator)]
        + [HistorySensor(coordinator)]
    )


class ActiveSensor(AlarmGovPlEntity, SensorEntity):
    """Liczba obowiązujących ostrzeżeń, w atrybucie ich treść."""

    _unrecorded_attributes = frozenset({"alerts"})

    def __init__(self, coordinator: AlarmGovPlCoordinator) -> None:
        """Utwórz czujnik."""
        super().__init__(coordinator, "active")

    @property
    def native_value(self) -> int:
        """Ile ostrzeżeń obowiązuje."""
        return len(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Najpilniejsze ostrzeżenia, najwyżej 20."""
        return {"alerts": self.coordinator.data[:20]}


class LevelSensor(AlarmGovPlEntity, SensorEntity):
    """Najwyższy obowiązujący poziom."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["none", "p1", "p2", "p3", "p4", "other"]

    def __init__(self, coordinator: AlarmGovPlCoordinator) -> None:
        """Utwórz czujnik."""
        super().__init__(coordinator, "level")

    @property
    def native_value(self) -> str:
        """Poziom najpilniejszego ostrzeżenia."""
        if not self.coordinator.data:
            return "none"
        priority = self.coordinator.data[0]["priority"]
        return priority.lower() if priority in LEVELS else "other"


class LatestSensor(AlarmGovPlEntity, SensorEntity):
    """Ostatni zgłoszony komunikat, także już odwołany."""

    _unrecorded_attributes = frozenset({"description", "instruction"})

    def __init__(self, coordinator: AlarmGovPlCoordinator) -> None:
        """Utwórz czujnik."""
        super().__init__(coordinator, "latest")

    @property
    def native_value(self) -> str | None:
        """Nagłówek komunikatu."""
        latest = self.coordinator.latest
        return str(latest["headline"])[:255] if latest else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Pełna treść komunikatu."""
        return self.coordinator.latest


class HistorySensor(AlarmGovPlEntity, SensorEntity):
    """Liczba komunikatów w historii, w atrybucie ich lista."""

    _unrecorded_attributes = frozenset({"history", "acknowledgements"})

    def __init__(self, coordinator: AlarmGovPlCoordinator) -> None:
        """Utwórz czujnik."""
        super().__init__(coordinator, "history")

    @property
    def native_value(self) -> int:
        """Ile komunikatów jest w historii."""
        return len(self.coordinator.history)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Komunikaty od najnowszego."""
        acks = self.coordinator.acks
        return {
            "history": self.coordinator.history,
            "acknowledgements": acks.items[:20] if acks else [],
        }
