"""Stałe integracji alarm.gov.pl."""

from __future__ import annotations

from datetime import timedelta

DOMAIN = "alarm_gov_pl"
VERSION = "0.1.0"

API_URL = "https://alarm.gov.pl/api/public"
PORTAL_URL = "https://alarm.gov.pl/"
USER_AGENT = f"ha-alarm-gov-pl/{VERSION} (+https://github.com/agrestbobo/ha-alarm-gov-pl)"
API_TIMEOUT = 10

CONF_TERYT = "teryt"
CONF_AREA = "obszar"
CONF_MIN_LEVEL = "najnizszy_poziom"
CONF_EXERCISES = "cwiczenia"
CONF_INTERVAL = "odpytywanie"

DEFAULT_MIN_LEVEL = "P4"
DEFAULT_EXERCISES = False
DEFAULT_INTERVAL = 60

WHOLE_COUNTRY = "PL"

# Zdarzenie na magistrali HA; typ w polu "type"
EVENT_ALERT = "alarm_gov_pl_alert"

# Po tylu minutach bez świeżych danych encje stają się niedostępne
MAX_DATA_AGE = timedelta(minutes=5)
