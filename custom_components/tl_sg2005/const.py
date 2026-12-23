"""Constants for the TP-LINK TL-SG2005 integration."""

from __future__ import annotations

from homeassistant.const import Platform

DOMAIN = "tl_sg2005"

BASE_URL = "https://smbcloud.tp-link.com.cn"
APP_TYPE = "SMBApp_iOS"
TERMINAL_VERSION = "8.4.5"

DEFAULT_NAME = "TP-LINK 商云"
DEFAULT_SCAN_INTERVAL = 30  # seconds
MIN_SCAN_INTERVAL = 10
MAX_SCAN_INTERVAL = 300

CONF_SCAN_INTERVAL = "scan_interval"
CONF_PROJECT_ID = "project_id"
CONF_PROJECT_NAME = "project_name"
CONF_ENTERPRISE_ID = "enterprise_id"
CONF_TERMINAL_UUID = "terminal_uuid"

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.SENSOR,
]

# TP-LINK error codes indicating invalid or expired session
AUTH_ERROR_CODES = {-10001, -40401, -40404, 401, 403}
