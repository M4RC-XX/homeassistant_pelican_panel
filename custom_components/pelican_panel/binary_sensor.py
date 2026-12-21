"""Binary sensor platform for Pelican Panel."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import PelicanConfigEntry
from .api import PelicanServerData
from .coordinator import PelicanDataUpdateCoordinator
from .entity import PelicanEntity


@dataclass(frozen=True, kw_only=True)
class PelicanBinarySensorEntityDescription(BinarySensorEntityDescription):
    """Describes a Pelican Panel binary sensor entity."""

    is_on_fn: Callable[[PelicanServerData], bool]


BINARY_SENSOR_DESCRIPTIONS: tuple[PelicanBinarySensorEntityDescription, ...] = (
    PelicanBinarySensorEntityDescription(
        key="running",
        translation_key="running",
        device_class=BinarySensorDeviceClass.RUNNING,
        is_on_fn=lambda srv: srv.state == "running",
    ),
    PelicanBinarySensorEntityDescription(
        key="node_maintenance",
        translation_key="node_maintenance",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=lambda srv: srv.is_node_under_maintenance,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PelicanConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Pelican Panel binary sensors with dynamic discovery for new servers."""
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
            PelicanBinarySensor(coordinator, server_id, description)
            for server_id in sorted(new_server_ids)
            for description in BINARY_SENSOR_DESCRIPTIONS
        ]
        known_servers.update(new_server_ids)
        async_add_entities(new_entities)

    _async_add_new_servers()
    entry.async_on_unload(coordinator.async_add_listener(_async_add_new_servers))


class PelicanBinarySensor(PelicanEntity, BinarySensorEntity):
    """Representation of a Pelican Panel binary sensor."""

    entity_description: PelicanBinarySensorEntityDescription

    def __init__(
        self,
        coordinator: PelicanDataUpdateCoordinator,
        server_id: str,
        description: PelicanBinarySensorEntityDescription,
    ) -> None:
        """Initialize the binary sensor."""
        super().__init__(coordinator, server_id)
        self.entity_description = description
        self._attr_unique_id = f"pelican_{server_id}_{description.key}"

    @property
    def is_on(self) -> bool | None:
        """Return True if the binary sensor condition is active."""
        server = self.server_data
        if server is None:
            return None
        return self.entity_description.is_on_fn(server)
