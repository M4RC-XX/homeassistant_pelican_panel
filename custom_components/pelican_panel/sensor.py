"""Sensor platform for Pelican Panel."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    EntityCategory,
    PERCENTAGE,
    UnitOfInformation,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import PelicanConfigEntry
from .api import PelicanServerData
from .const import SERVER_STATES
from .coordinator import PelicanDataUpdateCoordinator
from .entity import PelicanEntity


@dataclass(frozen=True, kw_only=True)
class PelicanSensorEntityDescription(SensorEntityDescription):
    """Describes a Pelican Panel sensor entity."""

    unique_id_suffix: str
    value_fn: Callable[[PelicanServerData], Any]
    extra_attrs_fn: Callable[[PelicanServerData], dict[str, Any]] | None = None
    requires_resources: bool = False


SENSOR_DESCRIPTIONS: tuple[PelicanSensorEntityDescription, ...] = (
    # --- Existing 14 sensors (exact unique_id suffixes preserved for seamless upgrades) ---
    PelicanSensorEntityDescription(
        key="status",
        unique_id_suffix="status",
        translation_key="status",
        device_class=SensorDeviceClass.ENUM,
        options=list(SERVER_STATES),
        icon="mdi:server",
        value_fn=lambda srv: srv.state,
        extra_attrs_fn=lambda srv: {
            "raw_state": srv.raw_state,
            "is_suspended": srv.is_suspended,
            "is_installing": srv.is_installing,
            "is_transferring": srv.is_transferring,
        },
    ),
    PelicanSensorEntityDescription(
        key="cpu_usage",
        unique_id_suffix="cpu_usage",
        translation_key="cpu_usage",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        icon="mdi:cpu-64-bit",
        requires_resources=True,
        value_fn=lambda srv: round(srv.resources.cpu_absolute, 2),
    ),
    PelicanSensorEntityDescription(
        key="memory_usage",
        unique_id_suffix="memory_usage",
        translation_key="memory_usage",
        device_class=SensorDeviceClass.DATA_SIZE,
        native_unit_of_measurement=UnitOfInformation.BYTES,
        suggested_unit_of_measurement=UnitOfInformation.GIBIBYTES,
        suggested_display_precision=2,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:memory",
        requires_resources=True,
        value_fn=lambda srv: srv.resources.memory_bytes,
    ),
    PelicanSensorEntityDescription(
        key="disk_usage",
        unique_id_suffix="disk_usage",
        translation_key="disk_usage",
        device_class=SensorDeviceClass.DATA_SIZE,
        native_unit_of_measurement=UnitOfInformation.BYTES,
        suggested_unit_of_measurement=UnitOfInformation.GIBIBYTES,
        suggested_display_precision=2,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:harddisk",
        requires_resources=True,
        value_fn=lambda srv: srv.resources.disk_bytes,
    ),
    PelicanSensorEntityDescription(
        key="network_in",
        unique_id_suffix="network_in",
        translation_key="network_in",
        device_class=SensorDeviceClass.DATA_SIZE,
        native_unit_of_measurement=UnitOfInformation.BYTES,
        suggested_unit_of_measurement=UnitOfInformation.MEBIBYTES,
        suggested_display_precision=2,
        state_class=SensorStateClass.TOTAL_INCREASING,
        icon="mdi:download-network",
        requires_resources=True,
        value_fn=lambda srv: srv.resources.network_rx_bytes,
    ),
    PelicanSensorEntityDescription(
        key="network_out",
        unique_id_suffix="network_out",
        translation_key="network_out",
        device_class=SensorDeviceClass.DATA_SIZE,
        native_unit_of_measurement=UnitOfInformation.BYTES,
        suggested_unit_of_measurement=UnitOfInformation.MEBIBYTES,
        suggested_display_precision=2,
        state_class=SensorStateClass.TOTAL_INCREASING,
        icon="mdi:upload-network",
        requires_resources=True,
        value_fn=lambda srv: srv.resources.network_tx_bytes,
    ),
    PelicanSensorEntityDescription(
        key="uptime",
        unique_id_suffix="uptime",
        translation_key="uptime",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        icon="mdi:clock-outline",
        requires_resources=True,
        value_fn=lambda srv: srv.resources.uptime_ms // 1000,
    ),
    PelicanSensorEntityDescription(
        key="memory_max",
        unique_id_suffix="memory_max",
        translation_key="memory_max",
        device_class=SensorDeviceClass.DATA_SIZE,
        native_unit_of_measurement=UnitOfInformation.MEBIBYTES,
        suggested_unit_of_measurement=UnitOfInformation.GIBIBYTES,
        suggested_display_precision=2,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:memory",
        value_fn=lambda srv: srv.memory_limit if srv.memory_limit > 0 else None,
        extra_attrs_fn=lambda srv: {"unlimited": srv.memory_limit == 0},
    ),
    PelicanSensorEntityDescription(
        key="disk_max",
        unique_id_suffix="disk_max",
        translation_key="disk_max",
        device_class=SensorDeviceClass.DATA_SIZE,
        native_unit_of_measurement=UnitOfInformation.MEBIBYTES,
        suggested_unit_of_measurement=UnitOfInformation.GIBIBYTES,
        suggested_display_precision=2,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:harddisk-plus",
        value_fn=lambda srv: srv.disk_limit if srv.disk_limit > 0 else None,
        extra_attrs_fn=lambda srv: {"unlimited": srv.disk_limit == 0},
    ),
    PelicanSensorEntityDescription(
        key="backup_limit",
        unique_id_suffix="backups",
        translation_key="backup_limit",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:backup-restore",
        value_fn=lambda srv: srv.backup_limit,
    ),
    PelicanSensorEntityDescription(
        key="database_limit",
        unique_id_suffix="databases",
        translation_key="database_limit",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:database",
        value_fn=lambda srv: srv.database_limit,
    ),
    PelicanSensorEntityDescription(
        key="allocations",
        unique_id_suffix="allocations",
        translation_key="allocations",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:transit-connection-variant",
        value_fn=lambda srv: srv.allocations_count,
        extra_attrs_fn=lambda srv: {
            "allocation_limit": srv.allocation_limit,
            "primary_address": srv.primary_address,
        },
    ),
    PelicanSensorEntityDescription(
        key="egg",
        unique_id_suffix="egg",
        translation_key="egg",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:penguin",
        value_fn=lambda srv: srv.egg,
    ),
    PelicanSensorEntityDescription(
        key="image",
        unique_id_suffix="image",
        translation_key="image",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:docker",
        value_fn=lambda srv: srv.image,
        extra_attrs_fn=lambda srv: {"docker_image": srv.docker_image},
    ),
    # --- Additional sensors enabled by Pelican Panel API ---
    PelicanSensorEntityDescription(
        key="node",
        unique_id_suffix="node",
        translation_key="node",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:server-network",
        value_fn=lambda srv: srv.node,
    ),
    PelicanSensorEntityDescription(
        key="cpu_limit",
        unique_id_suffix="cpu_limit",
        translation_key="cpu_limit",
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:speedometer",
        value_fn=lambda srv: srv.cpu_limit if srv.cpu_limit > 0 else None,
        extra_attrs_fn=lambda srv: {"unlimited": srv.cpu_limit == 0},
    ),
    PelicanSensorEntityDescription(
        key="disk_io_read",
        unique_id_suffix="disk_io_read",
        translation_key="disk_io_read",
        device_class=SensorDeviceClass.DATA_SIZE,
        native_unit_of_measurement=UnitOfInformation.BYTES,
        suggested_unit_of_measurement=UnitOfInformation.MEBIBYTES,
        suggested_display_precision=2,
        state_class=SensorStateClass.TOTAL_INCREASING,
        icon="mdi:harddisk",
        entity_registry_enabled_default=False,
        requires_resources=True,
        value_fn=lambda srv: srv.resources.disk_io_read_bytes,
    ),
    PelicanSensorEntityDescription(
        key="disk_io_write",
        unique_id_suffix="disk_io_write",
        translation_key="disk_io_write",
        device_class=SensorDeviceClass.DATA_SIZE,
        native_unit_of_measurement=UnitOfInformation.BYTES,
        suggested_unit_of_measurement=UnitOfInformation.MEBIBYTES,
        suggested_display_precision=2,
        state_class=SensorStateClass.TOTAL_INCREASING,
        icon="mdi:harddisk",
        entity_registry_enabled_default=False,
        requires_resources=True,
        value_fn=lambda srv: srv.resources.disk_io_write_bytes,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PelicanConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Pelican Panel sensors with dynamic discovery for new servers."""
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
            PelicanSensor(coordinator, server_id, description)
            for server_id in sorted(new_server_ids)
            for description in SENSOR_DESCRIPTIONS
        ]
        known_servers.update(new_server_ids)
        async_add_entities(new_entities)

    _async_add_new_servers()
    entry.async_on_unload(coordinator.async_add_listener(_async_add_new_servers))


class PelicanSensor(PelicanEntity, SensorEntity):
    """Representation of a Pelican Panel server sensor."""

    entity_description: PelicanSensorEntityDescription

    def __init__(
        self,
        coordinator: PelicanDataUpdateCoordinator,
        server_id: str,
        description: PelicanSensorEntityDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, server_id)
        self.entity_description = description
        self._attr_unique_id = f"pelican_{server_id}_{description.unique_id_suffix}"

    @property
    def available(self) -> bool:
        """Return True if server data (and resources if required) is available."""
        if not super().available:
            return False
        if self.entity_description.requires_resources:
            server = self.server_data
            return server is not None and server.resources_available
        return True

    @property
    def native_value(self) -> Any:
        """Return the state of the sensor."""
        server = self.server_data
        if server is None:
            return None
        return self.entity_description.value_fn(server)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return optional extra state attributes."""
        server = self.server_data
        if server is None or self.entity_description.extra_attrs_fn is None:
            return None
        return self.entity_description.extra_attrs_fn(server)
