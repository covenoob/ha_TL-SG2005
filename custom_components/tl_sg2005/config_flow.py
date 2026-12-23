"""Config flow for TP-LINK TL-SG2005 integration."""

from __future__ import annotations

from typing import Any
import uuid

from aiohttp import CookieJar
import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.helpers.aiohttp_client import async_create_clientsession

from .api import TLSG2005AuthError, TLSG2005Client, TLSG2005ConnectionError
from .const import (
    CONF_ENTERPRISE_ID,
    CONF_PROJECT_ID,
    CONF_PROJECT_NAME,
    CONF_SCAN_INTERVAL,
    CONF_TERMINAL_UUID,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_USERNAME): str,
        vol.Required(CONF_PASSWORD): str,
        vol.Optional(
            CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL
        ): vol.All(vol.Coerce(int), vol.Range(min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL)),
    }
)


class TLSG2005ConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for TP-LINK TL-SG2005."""

    VERSION = 1

    def __init__(self) -> None:
        self._user_input: dict[str, Any] = {}
        self._enterprise_id: str | None = None
        self._terminal_uuid: str = str(uuid.uuid4()).upper()
        self._projects: list[dict[str, Any]] = []

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle account credentials input."""
        errors: dict[str, str] = {}

        if user_input is not None:
            session = async_create_clientsession(self.hass, cookie_jar=CookieJar(unsafe=True))
            client = TLSG2005Client(
                session=session,
                username=user_input[CONF_USERNAME],
                password=user_input[CONF_PASSWORD],
                terminal_uuid=self._terminal_uuid,
            )
            try:
                await client.async_login()
                enterprises = await client.async_get_enterprises()
                if not enterprises:
                    errors["base"] = "no_projects"
                else:
                    self._enterprise_id = enterprises[0]["enterpriseId"]
                    self._projects = await client.async_get_projects(self._enterprise_id)
                    if not self._projects:
                        errors["base"] = "no_projects"
            except TLSG2005AuthError:
                errors["base"] = "invalid_auth"
            except TLSG2005ConnectionError:
                errors["base"] = "cannot_connect"
            except Exception:
                errors["base"] = "unknown"

            if not errors:
                self._user_input = user_input
                if len(self._projects) == 1:
                    return await self._async_create_project_entry(self._projects[0])
                return await self.async_step_select_project()

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
        )

    async def async_step_select_project(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Let user pick a project when multiple projects exist."""
        project_options = {
            p["projectId"]: p.get("projectName") or p["projectId"]
            for p in self._projects
        }

        if user_input is not None:
            pid = user_input[CONF_PROJECT_ID]
            project = next((p for p in self._projects if p["projectId"] == pid), None)
            if project is not None:
                return await self._async_create_project_entry(project)

        return self.async_show_form(
            step_id="select_project",
            data_schema=vol.Schema(
                {vol.Required(CONF_PROJECT_ID): vol.In(project_options)}
            ),
        )

    async def _async_create_project_entry(self, project: dict[str, Any]) -> ConfigFlowResult:
        """Finalize config entry creation for a selected project."""
        project_id = project["projectId"]
        project_name = project.get("projectName") or project_id

        await self.async_set_unique_id(project_id)
        self._abort_if_unique_id_configured()

        return self.async_create_entry(
            title=f"TP-LINK 商云 ({project_name})",
            data={
                CONF_USERNAME: self._user_input[CONF_USERNAME],
                CONF_PASSWORD: self._user_input[CONF_PASSWORD],
                CONF_SCAN_INTERVAL: self._user_input.get(
                    CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
                ),
                CONF_TERMINAL_UUID: self._terminal_uuid,
                CONF_ENTERPRISE_ID: self._enterprise_id,
                CONF_PROJECT_ID: project_id,
                CONF_PROJECT_NAME: project_name,
            },
        )
