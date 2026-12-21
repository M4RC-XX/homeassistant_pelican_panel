"""The Pelican Panel integration."""

from __future__ import annotations

import logging

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .api import PelicanApiClient, PelicanApiError
from .const import (
    ATTR_COMMAND,
    ATTR_DEVICE_ID,
    ATTR_SERVER_ID,
    CONF_API_KEY,
    CONF_PANEL_URL,
    CONF_VERIFY_SSL,
    DOMAIN,
    SERVICE_SEND_COMMAND,
)
from .coordinator import PelicanDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

type PelicanConfigEntry = ConfigEntry[PelicanDataUpdateCoordinator]

PLATFORMS: list[Platform] = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

SEND_COMMAND_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_DEVICE_ID): cv.string,
        vol.Optional(ATTR_SERVER_ID): cv.string,
        vol.Required(ATTR_COMMAND): cv.string,
    }
)


def _resolve_coordinator_and_server(
    hass: HomeAssistant,
    device_id: str | None,
    server_id: str | None,
) -> tuple[PelicanDataUpdateCoordinator, str]:
    """Resolve the target Pelican coordinator and server identifier."""
    if not device_id and not server_id:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="missing_target",
        )

    if device_id:
        device_reg = dr.async_get(hass)
        device = device_reg.async_get(device_id)
        if device is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="server_not_found",
            )

        resolved_server_id: str | None = None
        for identifier_domain, identifier_value in device.identifiers:
            if identifier_domain == DOMAIN:
                resolved_server_id = identifier_value
                break

        if not resolved_server_id:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="server_not_found",
            )

        for entry_id in device.config_entries:
            entry = hass.config_entries.async_get_entry(entry_id)
            if (
                entry is not None
                and entry.domain == DOMAIN
                and entry.state is ConfigEntryState.LOADED
            ):
                return entry.runtime_data, resolved_server_id

        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="server_not_found",
        )

    assert server_id is not None
    clean_server_id = server_id.strip()
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        coordinator: PelicanDataUpdateCoordinator = entry.runtime_data
        if coordinator.data and clean_server_id in coordinator.data:
            return coordinator, clean_server_id

    raise ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key="server_not_found",
    )


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the Pelican Panel component and register integration actions."""

    async def _async_handle_send_command(call: ServiceCall) -> None:
        """Handle the pelican_panel.send_command action."""
        command = call.data[ATTR_COMMAND].strip()
        if not command:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="empty_command",
            )

        coordinator, server_id = _resolve_coordinator_and_server(
            hass,
            call.data.get(ATTR_DEVICE_ID),
            call.data.get(ATTR_SERVER_ID),
        )

        try:
            await coordinator.api.async_send_command(server_id, command)
        except PelicanApiError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="command_failed",
                translation_placeholders={"server_id": server_id},
            ) from err

    if not hass.services.has_service(DOMAIN, SERVICE_SEND_COMMAND):
        hass.services.async_register(
            DOMAIN,
            SERVICE_SEND_COMMAND,
            _async_handle_send_command,
            schema=SEND_COMMAND_SCHEMA,
        )

    return True


async def async_setup_entry(hass: HomeAssistant, entry: PelicanConfigEntry) -> bool:
    """Set up Pelican Panel from a config entry."""
    verify_ssl = bool(entry.options.get(CONF_VERIFY_SSL, True))
    session = async_get_clientsession(hass, verify_ssl=verify_ssl)
    api = PelicanApiClient(
        session=session,
        url=entry.data[CONF_PANEL_URL],
        api_key=entry.data[CONF_API_KEY],
    )
    coordinator = PelicanDataUpdateCoordinator(hass, entry, api)

    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: PelicanConfigEntry) -> bool:
    """Unload a Pelican Panel config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_config_entry_device(
    hass: HomeAssistant,
    config_entry: PelicanConfigEntry,
    device_entry: dr.DeviceEntry,
) -> bool:
    """Allow users to remove stale server devices no longer present in the panel."""
    coordinator = config_entry.runtime_data
    active_ids = set(coordinator.data or {})
    return not any(
        identifier_domain == DOMAIN and identifier_value in active_ids
        for identifier_domain, identifier_value in device_entry.identifiers
    )
