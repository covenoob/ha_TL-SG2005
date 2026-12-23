"""The TP-LINK TL-SG2005 integration."""

from __future__ import annotations

from aiohttp import CookieJar

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_create_clientsession

from .api import TLSG2005Client
from .const import (
    CONF_ENTERPRISE_ID,
    CONF_PROJECT_ID,
    CONF_SCAN_INTERVAL,
    CONF_TERMINAL_UUID,
    DEFAULT_SCAN_INTERVAL,
    PLATFORMS,
)
from .coordinator import TLSG2005Coordinator

type TLSG2005ConfigEntry = ConfigEntry[TLSG2005Coordinator]


async def async_setup_entry(hass: HomeAssistant, entry: TLSG2005ConfigEntry) -> bool:
    """Set up TP-LINK TL-SG2005 from a config entry."""
    session = async_create_clientsession(hass, cookie_jar=CookieJar(unsafe=True))
    client = TLSG2005Client(
        session=session,
        username=entry.data[CONF_USERNAME],
        password=entry.data[CONF_PASSWORD],
        terminal_uuid=entry.data.get(CONF_TERMINAL_UUID),
        enterprise_id=entry.data.get(CONF_ENTERPRISE_ID),
        project_id=entry.data[CONF_PROJECT_ID],
    )

    coordinator = TLSG2005Coordinator(
        hass=hass,
        client=client,
        project_id=entry.data[CONF_PROJECT_ID],
        scan_interval=entry.options.get(
            CONF_SCAN_INTERVAL,
            entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
        ),
    )

    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: TLSG2005ConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
