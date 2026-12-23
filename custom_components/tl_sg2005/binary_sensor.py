"""Binary sensor platform for TP-LINK TL-SG2005."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import TLSG2005ConfigEntry
from .coordinator import TLSG2005Coordinator
from .entity import TLSG2005Entity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TLSG2005ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up TL-SG2005 binary sensors for every switch in the project."""
    coordinator = entry.runtime_data
    entities: list[BinarySensorEntity] = []

    for device_id, switch in (coordinator.data or {}).items():
        entities.append(TLSG2005OnlineSensor(coordinator, device_id))
        entities.append(TLSG2005UpgradableSensor(coordinator, device_id))
        entities.append(TLSG2005LoopbackSensor(coordinator, device_id))
        for port_id in sorted(switch.ports):
            entities.append(TLSG2005PortLinkSensor(coordinator, device_id, port_id))

    async_add_entities(entities)


class TLSG2005OnlineSensor(TLSG2005Entity, BinarySensorEntity):
    """Switch online status."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_name = "Online"

    def __init__(self, coordinator: TLSG2005Coordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id, "online")

    @property
    def is_on(self) -> bool | None:
        state = self.switch_state
        return state.online if state else None


class TLSG2005UpgradableSensor(TLSG2005Entity, BinarySensorEntity):
    """Firmware update available."""

    _attr_device_class = BinarySensorDeviceClass.UPDATE
    _attr_name = "Firmware Update Available"

    def __init__(self, coordinator: TLSG2005Coordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id, "upgradable")

    @property
    def is_on(self) -> bool | None:
        state = self.switch_state
        return state.upgradable if state else None


class TLSG2005LoopbackSensor(TLSG2005Entity, BinarySensorEntity):
    """Loopback detection enabled state."""

    _attr_name = "Loopback Detection"

    def __init__(self, coordinator: TLSG2005Coordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id, "loopback_enabled")

    @property
    def is_on(self) -> bool | None:
        state = self.switch_state
        return state.loopback_enabled if state else None


class TLSG2005PortLinkSensor(TLSG2005Entity, BinarySensorEntity):
    """Per-port link status (Up/Down)."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, coordinator: TLSG2005Coordinator, device_id: str, port_id: int) -> None:
        super().__init__(coordinator, device_id, f"port_{port_id}_link")
        self._port_id = port_id
        self._attr_name = f"Port {port_id} Link"

    @property
    def is_on(self) -> bool | None:
        state = self.switch_state
        if not state:
            return None
        port = state.ports.get(self._port_id)
        return port.link_up if port else None
