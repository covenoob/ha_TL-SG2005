"""Async API client for TP-LINK 商云 (TL-SG2005)."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
import logging
import re
from typing import Any
import uuid

from aiohttp import ClientError, ClientSession, ClientTimeout

from .const import APP_TYPE, AUTH_ERROR_CODES, BASE_URL, TERMINAL_VERSION

_LOGGER = logging.getLogger(__name__)

_SPEED_RE = re.compile(r"(\d+)\s*([GMK]?)", re.IGNORECASE)


class TLSG2005ApiError(Exception):
    """Base exception for TL-SG2005 API errors."""

    def __init__(self, message: str, error_code: int | None = None) -> None:
        super().__init__(message)
        self.error_code = error_code


class TLSG2005AuthError(TLSG2005ApiError):
    """Authentication failed or session expired."""


class TLSG2005ConnectionError(TLSG2005ApiError):
    """Network or connection error."""


@dataclass(slots=True)
class PortState:
    """Normalized state for a single switch port."""

    port_id: int
    name: str
    link_up: bool = False
    speed_mbps: int | None = None
    speed_label: str | None = None
    port_type: str | None = None
    port_media: str | None = None
    ps_value_1: int | None = None
    ps_value_2: int | None = None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class SwitchState:
    """Normalized state for a TL-SG2005 switch."""

    device_id: str
    name: str
    model: str = "TL-SG2005"
    online: bool = False
    ip: str | None = None
    mac: str | None = None
    firmware_version: str | None = None
    hardware_version: str | None = None
    upgradable: bool | None = None
    group_name: str | None = None
    loopback_enabled: bool | None = None
    manage_vlan_id: int | None = None
    vlan_count: int | None = None
    ports: dict[int, PortState] = field(default_factory=dict)
    raw: dict[str, Any] = field(default_factory=dict)


def parse_speed_mbps(speed_str: str | None) -> int | None:
    """Parse speed strings like '1000M', '100M', '1G' into Mbps."""
    if not speed_str:
        return None
    match = _SPEED_RE.search(speed_str)
    if not match:
        return None
    value = int(match.group(1))
    unit = match.group(2).upper()
    if unit == "G":
        return value * 1000
    if unit == "K":
        return max(1, value // 1000)
    return value


def _parse_ps_table(response_data: dict[str, Any]) -> dict[int, tuple[int | None, int | None]]:
    """Parse passthrough port.ps table entries like {'ps_1': '1,2,3'}."""
    parsed: dict[int, tuple[int | None, int | None]] = {}
    ps_list = response_data.get("port", {}).get("ps", [])
    if not isinstance(ps_list, list):
        return parsed
    for item in ps_list:
        if not isinstance(item, dict):
            continue
        for raw_val in item.values():
            if not isinstance(raw_val, str):
                continue
            parts = raw_val.split(",")
            if len(parts) < 3:
                continue
            try:
                port_id = int(parts[0])
                v1 = int(parts[1])
                v2 = int(parts[2])
            except ValueError:
                continue
            parsed[port_id] = (v1, v2)
    return parsed


class TLSG2005Client:
    """Async client for TP-LINK 商云 cloud API."""

    def __init__(
        self,
        session: ClientSession,
        username: str,
        password: str,
        terminal_uuid: str | None = None,
        enterprise_id: str | None = None,
        project_id: str | None = None,
        base_url: str = BASE_URL,
        timeout: int = 15,
    ) -> None:
        self._session = session
        self._username = username
        self._password = password
        self._terminal_uuid = terminal_uuid or str(uuid.uuid4()).upper()
        self._enterprise_id = enterprise_id
        self._project_id = project_id
        self._base_url = base_url.rstrip("/")
        self._timeout = ClientTimeout(total=timeout)
        self._logged_in = False

    @property
    def terminal_uuid(self) -> str:
        """Return terminal UUID used for login."""
        return self._terminal_uuid

    @property
    def enterprise_id(self) -> str | None:
        """Return active enterprise ID."""
        return self._enterprise_id

    @property
    def project_id(self) -> str | None:
        """Return active project ID."""
        return self._project_id

    def _build_headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/json,text/plain",
            "Content-Type": "application/json;charset=UTF-8",
            "User-Agent": APP_TYPE,
            "X-Terminal-Version": TERMINAL_VERSION,
            "Referer": self._base_url,
        }
        return headers

    async def _post(
        self,
        path: str,
        payload: dict[str, Any],
        *,
        retry_auth: bool = True,
    ) -> dict[str, Any]:
        """Send a POST request to TP-LINK 商云 and return parsed JSON."""
        url = f"{self._base_url}{path}"
        try:
            async with self._session.post(
                url,
                json=payload,
                headers=self._build_headers(),
                timeout=self._timeout,
            ) as resp:
                if resp.status in (401, 403):
                    if retry_auth and path != "/tums/account/v4/app/login":
                        _LOGGER.debug("Session HTTP %s on %s, re-authenticating", resp.status, path)
                        await self.async_login()
                        return await self._post(path, payload, retry_auth=False)
                    raise TLSG2005AuthError(f"HTTP {resp.status} from {path}", error_code=resp.status)
                if resp.status >= 400:
                    raise TLSG2005ApiError(f"HTTP {resp.status} from {path}", error_code=resp.status)
                data: dict[str, Any] = await resp.json(content_type=None)
        except (ClientError, asyncio.TimeoutError) as err:
            raise TLSG2005ConnectionError(f"Connection error on {path}: {err}") from err

        error_code = data.get("error_code", 0)
        if error_code != 0:
            if (
                retry_auth
                and path != "/tums/account/v4/app/login"
                and error_code in AUTH_ERROR_CODES
            ):
                _LOGGER.debug("Session error_code=%s on %s, re-authenticating", error_code, path)
                await self.async_login()
                return await self._post(path, payload, retry_auth=False)
            if error_code in AUTH_ERROR_CODES or path == "/tums/account/v4/app/login":
                raise TLSG2005AuthError(
                    f"TP-LINK 商云 auth error on {path}: code={error_code}, msg={data.get('msg') or data.get('message')}",
                    error_code=error_code,
                )
            raise TLSG2005ApiError(
                f"TP-LINK 商云 API error on {path}: code={error_code}, msg={data.get('msg') or data.get('message')}",
                error_code=error_code,
            )
        return data

    async def async_login(self) -> dict[str, Any]:
        """Authenticate against TP-LINK 商云 and establish session cookies."""
        data = await self._post(
            "/tums/account/v4/app/login",
            {
                "username": self._username,
                "password": self._password,
                "terminalUUID": self._terminal_uuid,
                "appType": APP_TYPE,
            },
            retry_auth=False,
        )
        result = data.get("result") or {}
        if isinstance(result, dict):
            status_code = result.get("statusCode")
            message = str(result.get("message") or "")
            normalized_msg = message.replace(" ", "").lower()
            if status_code not in (None, 0):
                # TP-LINK 商云 returns a non-zero statusCode (with error_code=0 and a valid
                # new Set-Cookie) when kicking a previous session from the same terminalUUID.
                if "previoussession" in normalized_msg and "expired" in normalized_msg:
                    _LOGGER.debug(
                        "Login kicked previous session for same terminalUUID (statusCode=%s): %s",
                        status_code,
                        message,
                    )
                else:
                    raise TLSG2005AuthError(
                        f"Login rejected: {message or status_code}",
                        error_code=status_code,
                    )
        self._logged_in = True
        return result

    async def async_ensure_login(self) -> None:
        """Ensure an active session exists."""
        if not self._logged_in:
            await self.async_login()

    async def async_get_enterprises(self) -> list[dict[str, Any]]:
        """List enterprises associated with the current account."""
        await self.async_ensure_login()
        data = await self._post("/tums/resource/v2/getEnterpriseList", {})
        result = data.get("result") or []
        return result if isinstance(result, list) else []

    async def async_get_projects(self, enterprise_id: str | None = None) -> list[dict[str, Any]]:
        """List projects containing switches under an enterprise."""
        await self.async_ensure_login()
        ent_id = enterprise_id or self._enterprise_id
        if not ent_id:
            enterprises = await self.async_get_enterprises()
            if not enterprises:
                return []
            ent_id = enterprises[0]["enterpriseId"]
            self._enterprise_id = ent_id

        data = await self._post(
            "/tums/resource/v2/getAllProjectInfo",
            {
                "limit": 50,
                "sort": [{"topTime": "desc"}, {"createTime": "desc"}],
                "filterAnd": {
                    "devMainTypeFilter": ["switch"],
                    "devAuthList": [0, 1, 100],
                    "enterpriseId": ent_id,
                },
                "start": 0,
            },
        )
        result = data.get("result") or {}
        projects = result.get("list") or []
        return projects if isinstance(projects, list) else []

    async def async_set_current_project(self, project_id: str) -> None:
        """Select active project context on server session."""
        await self.async_ensure_login()
        await self._post(
            "/tums/resource/v2/setCurrentProject",
            {"projectId": project_id},
        )
        self._project_id = project_id

    async def async_get_devices(self, project_id: str) -> list[dict[str, Any]]:
        """List NMS devices in a project."""
        await self.async_ensure_login()
        data = await self._post(
            "/tums/deviceManager/v2/getNmsDeviceWithRadioList",
            {"filterAnd": {"projectId": project_id}, "start": 0, "limit": 50},
        )
        result = data.get("result") or {}
        devices = result.get("list") or []
        return devices if isinstance(devices, list) else []

    async def async_get_port_info(self, project_id: str) -> dict[str, list[dict[str, Any]]]:
        """Batch-fetch port link status and speed for all devices in a project."""
        await self.async_ensure_login()
        data = await self._post("/tums/topo/v1/getPortInfo", {"projectId": project_id})
        mapping: dict[str, list[dict[str, Any]]] = {}
        for item in (data.get("result") or {}).get("devicePortInfoList") or []:
            dev_id = str(item.get("deviceIndex", ""))
            if dev_id:
                mapping[dev_id] = item.get("portInfo") or []
        return mapping

    async def async_passthrough(
        self,
        project_id: str,
        device_id: str,
        param: dict[str, Any],
        timeout_ms: int = 10000,
    ) -> dict[str, Any]:
        """Execute a read-only SLP passthrough request against a switch."""
        await self.async_ensure_login()
        data = await self._post(
            "/tums/devConfig/v1/passthroughWithTimeout",
            {
                "projectId": project_id,
                "devId": device_id,
                "param": param,
                "timeout": timeout_ms,
            },
        )
        return (data.get("result") or {}).get("responseData") or {}

    async def async_get_all_switch_states(
        self,
        project_id: str | None = None,
        *,
        include_passthrough: bool = True,
    ) -> dict[str, SwitchState]:
        """Fetch normalized state for all TL-SG2005 switches in the project."""
        pid = project_id or self._project_id
        if not pid:
            raise TLSG2005ApiError("project_id is required")

        await self.async_ensure_login()
        devices, port_info_map = await asyncio.gather(
            self.async_get_devices(pid),
            self.async_get_port_info(pid),
        )

        states: dict[str, SwitchState] = {}
        for dev in devices:
            dev_id = str(dev.get("deviceIndex", ""))
            if not dev_id:
                continue
            model = dev.get("deviceModel") or "TL-SG2005"
            if dev.get("deviceType") != "SMARTSWITCH" and "SG2005" not in model.upper():
                continue

            ports: dict[int, PortState] = {}
            for p in port_info_map.get(dev_id, []):
                try:
                    port_id = int(p.get("port", 0))
                except (TypeError, ValueError):
                    continue
                if port_id <= 0:
                    continue
                speed_label = p.get("speed")
                ports[port_id] = PortState(
                    port_id=port_id,
                    name=f"Port {port_id}",
                    link_up=str(p.get("linkStatus", "")).lower() == "on",
                    speed_mbps=parse_speed_mbps(speed_label),
                    speed_label=speed_label,
                    port_type=p.get("portType"),
                    port_media=p.get("portMedia"),
                    raw=p,
                )

            switch_state = SwitchState(
                device_id=dev_id,
                name=dev.get("deviceName") or f"TL-SG2005 ({dev_id})",
                model=model,
                online=dev.get("status") == 1,
                ip=dev.get("deviceIp"),
                mac=dev.get("deviceMac"),
                firmware_version=dev.get("firmwareVer"),
                hardware_version=dev.get("hardwareVer"),
                upgradable=dev.get("upgradable"),
                group_name=dev.get("groupName") or dev.get("deviceGroup"),
                ports=ports,
                raw=dev,
            )

            if include_passthrough and switch_state.online:
                await self._enrich_via_passthrough(pid, switch_state)

            states[dev_id] = switch_state

        return states

    async def _enrich_via_passthrough(self, project_id: str, switch_state: SwitchState) -> None:
        """Fetch optional SLP passthrough telemetry; failures are non-fatal."""
        try:
            ps_resp = await self.async_passthrough(
                project_id,
                switch_state.device_id,
                {"method": "get", "port": {"table": "ps", "para": {"start": 0, "end": 10}}},
            )
            ps_map = _parse_ps_table(ps_resp)
            for port_id, (v1, v2) in ps_map.items():
                if port_id in switch_state.ports:
                    switch_state.ports[port_id].ps_value_1 = v1
                    switch_state.ports[port_id].ps_value_2 = v2
        except TLSG2005ApiError as err:
            _LOGGER.debug("Passthrough port.ps failed for %s: %s", switch_state.device_id, err)

        try:
            lb_resp = await self.async_passthrough(
                project_id,
                switch_state.device_id,
                {"method": "get", "network": {"name": "loopback_global"}},
            )
            enable = lb_resp.get("network", {}).get("loopback_global", {}).get("enable")
            if enable in ("on", "off"):
                switch_state.loopback_enabled = enable == "on"
        except TLSG2005ApiError as err:
            _LOGGER.debug("Passthrough loopback failed for %s: %s", switch_state.device_id, err)

        try:
            mv_resp = await self.async_passthrough(
                project_id,
                switch_state.device_id,
                {"method": "get", "vlan": {"name": "manage_vlan"}},
            )
            vid = mv_resp.get("vlan", {}).get("manage_vlan", {}).get("vid")
            if vid is not None:
                switch_state.manage_vlan_id = int(vid)
        except (TLSG2005ApiError, ValueError) as err:
            _LOGGER.debug("Passthrough manage_vlan failed for %s: %s", switch_state.device_id, err)
