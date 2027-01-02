"""Stałe integracji alarm.gov.pl."""

from __future__ import annotations

from datetime import timedelta

DOMAIN = "alarm_gov_pl"
VERSION = "0.26.0b2"

API_URL = "https://alarm.gov.pl/api/public"
PORTAL_URL = "https://alarm.gov.pl/"
USER_AGENT = (
    f"ha-alarm-gov-pl/{VERSION} (+https://github.com/agrestbobo/ha-alarm-gov-pl)"
)
API_TIMEOUT = 10

CONF_TERYT = "teryt"
CONF_AREA = "obszar"
CONF_MIN_LEVEL = "najnizszy_poziom"
CONF_EXERCISES = "cwiczenia"
CONF_INTERVAL = "odpytywanie"
CONF_MAX_AGE = "brak_danych_po"
CONF_HAZARDS = "zagrozenia"
CONF_HISTORY_DAYS = "historia_dni"
CONF_HISTORY_MAX = "historia_wpisy"
CONF_HISTORY_EXERCISES = "historia_cwiczenia"
CONF_PANEL = "widok"

DEFAULT_MIN_LEVEL = "P4"
DEFAULT_EXERCISES = False
DEFAULT_INTERVAL = 60
DEFAULT_MAX_AGE = 5
DEFAULT_HISTORY_DAYS = 30
DEFAULT_HISTORY_MAX = 50
MIN_INTERVAL = 60  # portal prosi, by nie odświeżać częściej

WHOLE_COUNTRY = "PL"

# Zdarzenie na magistrali HA; typ w polu "type"
EVENT_ALERT = "alarm_gov_pl_alert"

EVENT_ACK = "alarm_gov_pl_potwierdzono"
SERVICE_TEST = "wyslij_probne"
SERVICE_ACK = "potwierdz"
SERVICE_BOARD = "pokaz_plansze"
SERVICE_RADIO = "sprawdz_meshcore"
SERVICE_CHANNELS = "kanaly_radia"
SERVICE_SEND = "nadaj"
SERVICE_ALARM = "stan_alarmu"
SERVICE_READING = "kolejka_czytania"
PANEL_URL = "alarm-gov-pl"

# Historię z serwera pobieramy po każdej zmianie i co tyle czasu
HISTORY_INTERVAL = timedelta(hours=1)

# Starszej kopii z serwera pośredniego nie przyjmujemy
MAX_CACHE_AGE = timedelta(minutes=5)
