"""Button platform for Pelican Panel server power actions."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.button import (
    ButtonDeviceClass,
    ButtonEntity,
    ButtonEntityDescription,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import PelicanConfigEntry
from .api import PelicanApiError
from .const import (
    DOMAIN,
    POWER_SIGNAL_KILL,
    POWER_SIGNAL_RESTART,
    POWER_SIGNAL_START,
    POWER_SIGNAL_STOP,
)
from .coordinator import PelicanDataUpdateCoordinator
from .entity import PelicanEntity


@dataclass(frozen=True, kw_only=True)
class PelicanButtonEntityDescription(ButtonEntityDescription):
    """Describes a Pelican Panel power button entity."""

    signal: str


BUTTON_DESCRIPTIONS: tuple[PelicanButtonEntityDescription, ...] = (
    # Existing 3 buttons (exact unique_ids preserved: pelican_{server_id}_{signal})
    PelicanButtonEntityDescription(
        key="start",
        translation_key="start",
        icon="mdi:play",
        signal=POWER_SIGNAL_START,
    ),
    PelicanButtonEntityDescription(
        key="stop",
        translation_key="stop",
        icon="mdi:stop",
        signal=POWER_SIGNAL_STOP,
    ),
    PelicanButtonEntityDescription(
        key="restart",
        translation_key="restart",
        device_class=ButtonDeviceClass.RESTART,
        icon="mdi:restart",
        signal=POWER_SIGNAL_RESTART,
    ),
    # New hard-kill button, disabled by default to prevent accidental data loss
    PelicanButtonEntityDescription(
        key="kill",
        translation_key="kill",
        icon="mdi:skull-crossbones",
        entity_registry_enabled_default=False,
        signal=POWER_SIGNAL_KILL,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PelicanConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Pelican Panel power buttons with dynamic discovery for new servers."""
    coordinator = entry.runtime_data
    known_servers: set[str] = set()

    @callback
    def _async_add_new_servers() -> None:
        if not coordinator.data:
            return
        new_server_ids = set(coordinator.data) - known_servers
        if not new_server_ids:
            return

        new_entities = [
            PelicanPowerButton(coordinator, server_id, description)
            for server_id in sorted(new_server_ids)
            for description in BUTTON_DESCRIPTIONS
        ]
        known_servers.update(new_server_ids)
        async_add_entities(new_entities)

    _async_add_new_servers()
    entry.async_on_unload(coordinator.async_add_listener(_async_add_new_servers))


class PelicanPowerButton(PelicanEntity, ButtonEntity):
    """Button entity to trigger a Pelican server power signal."""

    entity_description: PelicanButtonEntityDescription

    def __init__(
        self,
        coordinator: PelicanDataUpdateCoordinator,
        server_id: str,
        description: PelicanButtonEntityDescription,
    ) -> None:
        """Initialize the power button."""
        super().__init__(coordinator, server_id)
        self.entity_description = description
        self._attr_unique_id = f"pelican_{server_id}_{description.signal}"

    async def async_press(self) -> None:
        """Send the configured power signal to the Pelican server."""
        try:
            await self.coordinator.api.async_send_power(
                self._server_id, self.entity_description.signal
            )
        except PelicanApiError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="power_action_failed",
                translation_placeholders={
                    "action": self.entity_description.signal,
                    "server_id": self._server_id,
                },
            ) from err

        await self.coordinator.async_request_refresh()
