"""Karta ma być na liście zasobów, zanim integracja wstanie."""

from unittest.mock import patch

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.alarm_gov_pl import async_remove_entry, zasob
from custom_components.alarm_gov_pl.const import VERSION
from homeassistant.setup import async_setup_component

URL = "/alarm_gov_pl_karta/karta.js"


def urls(hass):
    return [item["url"] for item in hass.data["lovelace"].resources.async_items()]


async def test_resource(hass, hass_client):
    assert await async_setup_component(hass, "lovelace", {})
    resources = hass.data["lovelace"].resources
    await resources.async_get_info()
    for url in ("/local/inna.js", f"{URL}?v=0.1", f"{URL}?v=0.2"):
        await resources.async_create_item({"res_type": "module", "url": url})
    await zasob.async_add_resource(hass)
    await zasob.async_add_resource(hass)
    assert urls(hass) == ["/local/inna.js", f"{URL}?v={VERSION}"]

    assert await async_setup_component(hass, "http", {})
    await zasob.async_serve_card(hass)
    answer = await (await hass_client()).get(f"{URL}?v={VERSION}")
    assert answer.status == 200
    assert "max-age" in answer.headers["Cache-Control"]

    # Wpis znika dopiero z ostatnim obszarem
    entries = [MockConfigEntry(domain="alarm_gov_pl", title=name) for name in "ab"]
    for entry in entries:
        entry.add_to_hass(hass)
    await async_remove_entry(hass, entries[0])
    assert len(urls(hass)) == 2
    with patch.object(hass.config_entries, "async_entries", return_value=[]):
        await async_remove_entry(hass, entries[1])
    assert urls(hass) == ["/local/inna.js"]


async def test_yaml_dashboards(hass):
    """Listy z pliku YAML nie ruszamy i nie zgłaszamy błędu."""
    config = {"lovelace": {"mode": "yaml", "resources": []}}
    assert await async_setup_component(hass, "lovelace", config)
    await zasob.async_add_resource(hass)
    await zasob.async_remove_resource(hass)
