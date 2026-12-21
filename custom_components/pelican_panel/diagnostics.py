"""Diagnostics support for Pelican Panel with strict secret redaction."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import PelicanConfigEntry
from .const import CONF_API_KEY

TO_REDACT = {
    CONF_API_KEY,
    "api_key",
    "authorization",
    "Authorization",
    "email",
    "primary_address",
    "ip",
    "ip_alias",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: PelicanConfigEntry
) -> dict[str, Any]:
    """Return redacted diagnostics for a Pelican Panel config entry."""
    coordinator = entry.runtime_data

    servers_dump = {
        server_id: asdict(server)
        for server_id, server in (coordinator.data or {}).items()
    }

    return async_redact_data(
        {
            "entry": {
                "entry_id": entry.entry_id,
                "title": entry.title,
                "version": entry.version,
                "data": dict(entry.data),
                "options": dict(entry.options),
            },
            "coordinator": {
                "last_update_success": coordinator.last_update_success,
                "update_interval_seconds": (
                    int(coordinator.update_interval.total_seconds())
                    if coordinator.update_interval
                    else None
                ),
                "server_type": coordinator.server_type,
                "server_count": len(servers_dump),
            },
            "servers": servers_dump,
        },
        TO_REDACT,
    )
