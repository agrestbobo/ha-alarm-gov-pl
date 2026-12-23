"""Wspólna część encji."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_AREA, DOMAIN, PORTAL_URL
from .coordinator import AlarmGovPlCoordinator


class AlarmGovPlEntity(CoordinatorEntity[AlarmGovPlCoordinator]):
    """Encja jednego obszaru."""

    _attr_has_entity_name = True
    _attr_attribution = "Dane: alarm.gov.pl. Integracja nieoficjalna."

    def __init__(self, coordinator: AlarmGovPlCoordinator, key: str) -> None:
        """Ustaw identyfikatory i urządzenie."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=f"Ostrzeżenia {entry.data[CONF_AREA]}",
            manufacturer="alarm.gov.pl (nieoficjalnie)",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=PORTAL_URL,
        )
