"""Base entity for the Pelican Panel integration."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import PelicanServerData
from .const import DOMAIN
from .coordinator import PelicanDataUpdateCoordinator


class PelicanEntity(CoordinatorEntity[PelicanDataUpdateCoordinator]):
    """Shared base entity for Pelican Panel servers."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: PelicanDataUpdateCoordinator,
        server_id: str,
    ) -> None:
        """Initialize the base entity."""
        super().__init__(coordinator)
        self._server_id = server_id

    @property
    def server_data(self) -> PelicanServerData | None:
        """Return the current data for this server, or None if no longer present."""
        if not self.coordinator.data:
            return None
        return self.coordinator.data.get(self._server_id)

    @property
    def available(self) -> bool:
        """Return True if the coordinator succeeded and this server is present."""
        return super().available and self.server_data is not None

    @property
    def device_info(self) -> DeviceInfo:
        """Return DeviceInfo linking entities to the Pelican server device."""
        server = self.server_data
        return DeviceInfo(
            identifiers={(DOMAIN, self._server_id)},
            name=server.name if server is not None else self._server_id,
            manufacturer="Pelican Panel",
            model=server.egg if server is not None else None,
            sw_version=server.image if server is not None else None,
            configuration_url=f"{self.coordinator.api.url}/server/{self._server_id}",
        )
