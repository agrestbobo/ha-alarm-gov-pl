"""Czujniki binarne ostrzeżeń."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONF_AREA
from .coordinator import AlarmGovPlConfigEntry, AlarmGovPlCoordinator
from .entity import AlarmGovPlEntity
from .logic import rank

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AlarmGovPlConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Dodaj czujniki binarne."""
    coordinator = entry.runtime_data
    async_add_entities([DangerSensor(coordinator), ConnectionSensor(coordinator)])


class DangerSensor(AlarmGovPlEntity, BinarySensorEntity):
    """Włączony, gdy obowiązuje ostrzeżenie P1 lub P2."""

    _attr_device_class = BinarySensorDeviceClass.SAFETY

    def __init__(self, coordinator: AlarmGovPlCoordinator) -> None:
        """Utwórz czujnik."""
        super().__init__(coordinator, "danger")

    @property
    def is_on(self) -> bool:
        """Czy jest pilne ostrzeżenie."""
        return any(rank(alert["priority"]) <= 2 for alert in self.coordinator.data)


class ConnectionSensor(AlarmGovPlEntity, BinarySensorEntity):
    """Czy ostatnie pobranie danych się udało."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: AlarmGovPlCoordinator) -> None:
        """Utwórz czujnik."""
        super().__init__(coordinator, "connection")

    @property
    def available(self) -> bool:
        """Ten czujnik ma działać właśnie wtedy, gdy danych nie ma."""
        return True

    @property
    def is_on(self) -> bool:
        """Stan połączenia."""
        return self.coordinator.connected

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Kod obszaru, potrzebny w automatyzacjach, i czy jest jeszcze w wykazie."""
        found = {"teryt": self.coordinator.teryt}
        register = self.coordinator.register
        if register and (notice := register.notice(self.coordinator.teryt)):
            found["wykaz"] = {
                **notice,
                "obszar": self.coordinator.config_entry.data[CONF_AREA],
                "wpis": self.coordinator.config_entry.entry_id,
            }
        return found
