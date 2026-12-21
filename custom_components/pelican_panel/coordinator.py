"""DataUpdateCoordinator for Pelican Panel."""

from __future__ import annotations

from datetime import timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    PelicanApiClient,
    PelicanApiError,
    PelicanAuthError,
    PelicanRateLimitError,
    PelicanServerData,
)
from .const import (
    CONF_SERVER_TYPE,
    CONF_UPDATE_INTERVAL,
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
    SERVER_TYPE_DEFAULT,
)

_LOGGER = logging.getLogger(__name__)


class PelicanDataUpdateCoordinator(DataUpdateCoordinator[dict[str, PelicanServerData]]):
    """Class to manage fetching Pelican Panel server data."""

    config_entry: ConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: ConfigEntry,
        api: PelicanApiClient,
    ) -> None:
        """Initialize the coordinator."""
        update_interval = int(
            config_entry.options.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL)
        )
        self.api = api
        self.server_type: str = str(
            config_entry.options.get(CONF_SERVER_TYPE, SERVER_TYPE_DEFAULT)
        )

        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=update_interval),
        )

    async def _async_update_data(self) -> dict[str, PelicanServerData]:
        """Fetch latest server list and resource utilization from Pelican Panel."""
        try:
            return await self.api.async_get_servers(server_type=self.server_type)
        except PelicanAuthError as err:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN,
                translation_key="auth_failed",
            ) from err
        except PelicanRateLimitError as err:
            raise UpdateFailed(
                f"Rate limited by Pelican Panel: {err}",
                retry_after=err.retry_after,
            ) from err
        except PelicanApiError as err:
            raise UpdateFailed(
                f"Error communicating with Pelican Panel API: {err}"
            ) from err
