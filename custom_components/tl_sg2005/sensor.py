"""Sensor platform for TP-LINK TL-SG2005."""

from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfDataRate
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
    """Set up TL-SG2005 sensors for every switch in the project."""
    coordinator = entry.runtime_data
    entities: list[SensorEntity] = []

    for device_id, switch in (coordinator.data or {}).items():
        entities.append(TLSG2005IpSensor(coordinator, device_id))
        entities.append(TLSG2005ManageVlanSensor(coordinator, device_id))
        for port_id in sorted(switch.ports):
            entities.extend(
                [
                    TLSG2005PortSpeedSensor(coordinator, device_id, port_id),
                    TLSG2005PortPsSensor(coordinator, device_id, port_id, 1),
                    TLSG2005PortPsSensor(coordinator, device_id, port_id, 2),
                ]
            )

    async_add_entities(entities)


class TLSG2005IpSensor(TLSG2005Entity, SensorEntity):
    """Switch LAN IP address."""

    _attr_name = "IP Address"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: TLSG2005Coordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id, "ip")

    @property
    def native_value(self) -> str | None:
        state = self.switch_state
        return state.ip if state else None


class TLSG2005ManageVlanSensor(TLSG2005Entity, SensorEntity):
    """Switch management VLAN ID."""

    _attr_name = "Management VLAN"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: TLSG2005Coordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id, "manage_vlan")

    @property
    def native_value(self) -> int | None:
        state = self.switch_state
        return state.manage_vlan_id if state else None


class TLSG2005PortSpeedSensor(TLSG2005Entity, SensorEntity):
    """Per-port negotiated link speed in Mbps."""

    _attr_device_class = SensorDeviceClass.DATA_RATE
    _attr_native_unit_of_measurement = UnitOfDataRate.MEGABITS_PER_SECOND
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: TLSG2005Coordinator, device_id: str, port_id: int) -> None:
        super().__init__(coordinator, device_id, f"port_{port_id}_speed")
        self._port_id = port_id
        self._attr_name = f"Port {port_id} Speed"

    @property
    def native_value(self) -> int | None:
        state = self.switch_state
        if not state:
            return None
        port = state.ports.get(self._port_id)
        return port.speed_mbps if port else None


class TLSG2005PortPsSensor(TLSG2005Entity, SensorEntity):
    """Raw port counter from TP-LINK passthrough table `ps` (slot 1/2)."""

    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        coordinator: TLSG2005Coordinator,
        device_id: str,
        port_id: int,
        slot: int,
    ) -> None:
        super().__init__(coordinator, device_id, f"port_{port_id}_ps_{slot}")
        self._port_id = port_id
        self._slot = slot
        self._attr_name = f"Port {port_id} Counter {slot}"

    @property
    def native_value(self) -> int | None:
        state = self.switch_state
        if not state:
            return None
        port = state.ports.get(self._port_id)
        if not port:
            return None
        return port.ps_value_1 if self._slot == 1 else port.ps_value_2
