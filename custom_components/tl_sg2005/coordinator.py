"""DataUpdateCoordinator for TP-LINK TL-SG2005."""

from __future__ import annotations

from datetime import timedelta
import logging

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    SwitchState,
    TLSG2005ApiError,
    TLSG2005AuthError,
    TLSG2005Client,
)
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


class TLSG2005Coordinator(DataUpdateCoordinator[dict[str, SwitchState]]):
    """Coordinator to poll all TL-SG2005 switches in a TP-LINK 商云 project."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: TLSG2005Client,
        project_id: str,
        scan_interval: int,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{project_id}",
            update_interval=timedelta(seconds=scan_interval),
        )
        self.client = client
        self.project_id = project_id

    async def _async_update_data(self) -> dict[str, SwitchState]:
        """Fetch latest states for all switches in the project."""
        try:
            return await self.client.async_get_all_switch_states(self.project_id)
        except TLSG2005AuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except TLSG2005ApiError as err:
            raise UpdateFailed(f"Error communicating with TP-LINK 商云: {err}") from err
