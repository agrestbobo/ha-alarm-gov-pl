"""Encja zdarzeń: nowe, zmienione i odwołane ostrzeżenie."""

from __future__ import annotations

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import AlarmGovPlConfigEntry, AlarmGovPlCoordinator
from .entity import AlarmGovPlEntity
from .logic import EVENT_TYPES

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AlarmGovPlConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Dodaj encję zdarzeń."""
    async_add_entities([AlertEventEntity(entry.runtime_data)])


class AlertEventEntity(AlarmGovPlEntity, EventEntity):
    """Ostatnia zmiana w ostrzeżeniach."""

    _attr_event_types = EVENT_TYPES
    _unrecorded_attributes = frozenset({"description", "instruction"})

    def __init__(self, coordinator: AlarmGovPlCoordinator) -> None:
        """Utwórz encję."""
        super().__init__(coordinator, "alert")

    @callback
    def _handle_coordinator_update(self) -> None:
        for data in self.coordinator.new_events:
            self._trigger_event(
                data["type"], {k: v for k, v in data.items() if k != "type"}
            )
            self.async_write_ha_state()
        super()._handle_coordinator_update()
