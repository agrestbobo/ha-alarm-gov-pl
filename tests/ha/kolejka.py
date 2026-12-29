"""Prawdziwa kolejka integracji do testów schematów."""

from custom_components.alarm_gov_pl.czytanie import async_get_reading


def register_queue(hass):
    """Prawdziwa kolejka czytania bez reszty integracji."""
    reading = async_get_reading(hass)

    async def queue(call):
        data = call.data
        if data["krok"] == "poczatek":
            seconds, old = float(data["sekundy"]), data.get("zastepuje", "")
            reading.devices(data["telefon"], data.get("urzadzenia", []))
            return reading.start(
                data["telefon"], data["identyfikator"], data["poziom"], seconds, old
            )
        if data["krok"] == "powtorka":
            seconds = float(data["sekundy"])
            return reading.again(data["telefon"], data["identyfikator"], seconds)
        if data["krok"] == "czytanie":
            return reading.mine(data["telefon"], data["identyfikator"])
        return reading.stop(data["telefon"], data["identyfikator"])

    hass.services.async_register(
        "alarm_gov_pl", "kolejka_czytania", queue, supports_response="optional"
    )
