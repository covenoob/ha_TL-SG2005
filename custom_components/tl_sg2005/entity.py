"""Base entity for TP-LINK TL-SG2005."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import SwitchState
from .const import DOMAIN
from .coordinator import TLSG2005Coordinator


class TLSG2005Entity(CoordinatorEntity[TLSG2005Coordinator]):
    """Base entity bound to a specific TL-SG2005 switch."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: TLSG2005Coordinator,
        device_id: str,
        unique_suffix: str,
    ) -> None:
        super().__init__(coordinator)
        self._device_id = device_id
        self._attr_unique_id = f"{device_id}_{unique_suffix}"
        state = self.switch_state
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            name=state.name if state else f"TL-SG2005 ({device_id})",
            manufacturer="TP-LINK",
            model=state.model if state else "TL-SG2005",
            sw_version=state.firmware_version if state else None,
            hw_version=state.hardware_version if state else None,
        )

    @property
    def switch_state(self) -> SwitchState | None:
        """Return latest SwitchState for this entity's device."""
        if not self.coordinator.data:
            return None
        return self.coordinator.data.get(self._device_id)
