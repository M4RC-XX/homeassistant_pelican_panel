"""Async API client for Pelican Panel (and compatible Pterodactyl forks)."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
import logging
from typing import Any

import aiohttp

from .const import (
    API_PER_PAGE,
    API_TIMEOUT,
    MAX_CONCURRENT_REQUESTS,
    SERVER_STATES,
    SERVER_TYPE_DEFAULT,
)

_LOGGER = logging.getLogger(__name__)


class PelicanApiError(Exception):
    """Base exception for Pelican Panel API errors."""


class PelicanAuthError(PelicanApiError):
    """Raised when authentication or authorization fails (HTTP 401/403)."""


class PelicanConnectionError(PelicanApiError):
    """Raised when the Pelican Panel cannot be reached or returns server errors."""


class PelicanRateLimitError(PelicanApiError):
    """Raised when the Pelican Panel rate-limits requests (HTTP 429)."""

    def __init__(self, message: str, retry_after: int | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class PelicanServerConflictError(PelicanApiError):
    """Raised when a server is in a conflict state (HTTP 409)."""


@dataclass(slots=True)
class PelicanAccount:
    """Representation of the authenticated Pelican Panel user account."""

    uuid: str
    username: str
    email: str
    root_admin: bool


@dataclass(slots=True)
class PelicanServerResources:
    """Live resource utilization for a Pelican server."""

    cpu_absolute: float = 0.0
    memory_bytes: int = 0
    disk_bytes: int = 0
    network_rx_bytes: int = 0
    network_tx_bytes: int = 0
    disk_io_read_bytes: int = 0
    disk_io_write_bytes: int = 0
    uptime_ms: int = 0


@dataclass(slots=True)
class PelicanServerData:
    """Combined server metadata and live resource utilization."""

    identifier: str
    uuid: str
    name: str
    node: str
    is_node_under_maintenance: bool
    status: str | None
    is_suspended: bool
    is_installing: bool
    is_transferring: bool
    state: str
    raw_state: str
    resources: PelicanServerResources
    memory_limit: int
    disk_limit: int
    cpu_limit: int
    swap_limit: int
    backup_limit: int
    database_limit: int
    allocation_limit: int
    allocations_count: int
    primary_address: str | None
    egg: str
    image: str
    docker_image: str
    resources_available: bool = True


def _normalize_state(raw_state: str | None) -> str:
    """Normalize any API state string into a valid SERVER_STATES enum value."""
    if not raw_state:
        return "unknown"
    normalized = str(raw_state).strip().lower()
    if normalized in SERVER_STATES:
        return normalized
    return "unknown"


def _extract_egg_name(srv_attr: dict[str, Any], fallback_image: str) -> str:
    """Extract egg name from ServerData relationships across Pelican & Pterodactyl formats."""
    egg_rel = srv_attr.get("relationships", {}).get("egg")
    egg_name: str | None = None

    if isinstance(egg_rel, dict):
        if isinstance(egg_rel.get("attributes"), dict):
            egg_name = egg_rel["attributes"].get("name")
        elif isinstance(egg_rel.get("data"), dict) and isinstance(
            egg_rel["data"].get("attributes"), dict
        ):
            egg_name = egg_rel["data"]["attributes"].get("name")
        elif isinstance(egg_rel.get("name"), str):
            egg_name = egg_rel.get("name")

    if egg_name and egg_name.strip():
        return egg_name.strip()
    return fallback_image


def _extract_allocations(srv_attr: dict[str, Any]) -> tuple[int, str | None]:
    """Return allocation count and primary connection address (host:port)."""
    allocations_rel = srv_attr.get("relationships", {}).get("allocations", {})
    allocations = (
        allocations_rel.get("data", [])
        if isinstance(allocations_rel, dict)
        else []
    )
    if not isinstance(allocations, list):
        return 0, None

    primary_address: str | None = None
    for alloc in allocations:
        attrs = alloc.get("attributes", {}) if isinstance(alloc, dict) else {}
        if attrs.get("is_default"):
            host = attrs.get("ip_alias") or attrs.get("ip")
            port = attrs.get("port")
            if host and port is not None:
                primary_address = f"{host}:{port}"
            break

    return len(allocations), primary_address


def _parse_retry_after(header_value: str | None) -> int | None:
    """Parse an integer Retry-After header value safely."""
    if not header_value:
        return None
    try:
        seconds = int(header_value.strip())
    except ValueError:
        return None
    return max(seconds, 1)


def _conflict_state_from_server(srv_attr: dict[str, Any]) -> str | None:
    """Determine if a server is in a Pelican conflict state before querying /resources.

    Mirrors Pelican's Server::isInConflictState() so we avoid predictable HTTP 409 calls:
    suspended, node under maintenance, not installed / installing, restoring backup,
    install/reinstall failed, or transferring.
    """
    if srv_attr.get("is_node_under_maintenance"):
        return "maintenance"

    panel_status = srv_attr.get("status")
    if isinstance(panel_status, str) and panel_status.strip():
        return _normalize_state(panel_status)

    # Legacy/deprecated flags kept as fallback for older Pelican & Pterodactyl panels
    if srv_attr.get("is_suspended"):
        return "suspended"
    if srv_attr.get("is_installing"):
        return "installing"
    if srv_attr.get("is_transferring"):
        return "transferring"

    return None


class PelicanApiClient:
    """Asynchronous HTTP client for the Pelican Panel Client API."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        url: str,
        api_key: str,
    ) -> None:
        """Initialize the API client."""
        self._session = session
        self.url = url.strip().rstrip("/")
        self._headers = {
            "Authorization": f"Bearer {api_key.strip()}",
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": "HomeAssistant/PelicanPanelIntegration",
        }
        self._timeout = aiohttp.ClientTimeout(total=API_TIMEOUT)

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_data: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        """Execute an authenticated HTTP request against the Pelican Client API."""
        url = f"{self.url}{path}"
        try:
            async with self._session.request(
                method,
                url,
                headers=self._headers,
                params=params,
                json=json_data,
                timeout=self._timeout,
            ) as resp:
                if resp.status in (401, 403):
                    raise PelicanAuthError(
                        f"Authentication failed for {path} (HTTP {resp.status})"
                    )
                if resp.status == 429:
                    retry_after = _parse_retry_after(resp.headers.get("Retry-After"))
                    raise PelicanRateLimitError(
                        f"Rate limit exceeded on {path} (HTTP 429)",
                        retry_after=retry_after,
                    )
                if resp.status == 409:
                    raise PelicanServerConflictError(
                        f"Server conflict state on {path} (HTTP 409)"
                    )
                if resp.status >= 500:
                    raise PelicanConnectionError(
                        f"Pelican Panel server error on {path} (HTTP {resp.status})"
                    )
                if resp.status == 204:
                    return None
                if resp.status >= 400:
                    raise PelicanApiError(
                        f"Unexpected API response on {path} (HTTP {resp.status})"
                    )
                return await resp.json()
        except PelicanApiError:
            raise
        except TimeoutError as err:
            raise PelicanConnectionError(
                f"Request timed out for {path}"
            ) from err
        except aiohttp.ClientError as err:
            raise PelicanConnectionError(
                f"Connection error for {path}: {err.__class__.__name__}"
            ) from err
        except ValueError as err:
            raise PelicanApiError(
                f"Invalid JSON response from {path}"
            ) from err

    async def async_get_account(self) -> PelicanAccount:
        """Fetch account information for the configured API key."""
        payload = await self._request("GET", "/api/client/account")
        if not isinstance(payload, dict) or not isinstance(
            payload.get("attributes"), dict
        ):
            raise PelicanApiError("Malformed account response from Pelican Panel")

        attrs = payload["attributes"]
        return PelicanAccount(
            uuid=str(attrs.get("uuid", "")),
            username=str(attrs.get("username", "Pelican")),
            email=str(attrs.get("email", "")),
            root_admin=bool(attrs.get("root_admin", attrs.get("admin", False))),
        )

    async def _async_list_all_servers(
        self, server_type: str = SERVER_TYPE_DEFAULT
    ) -> list[dict[str, Any]]:
        """Fetch all accessible servers across all pages with egg & allocations included."""
        servers: list[dict[str, Any]] = []
        page = 1

        while True:
            params: dict[str, Any] = {
                "include": "egg",
                "per_page": API_PER_PAGE,
                "page": page,
            }
            if server_type and server_type != SERVER_TYPE_DEFAULT:
                params["type"] = server_type

            payload = await self._request("GET", "/api/client", params=params)
            if not isinstance(payload, dict):
                raise PelicanApiError("Malformed server list response")

            page_data = payload.get("data", [])
            if isinstance(page_data, list):
                servers.extend(page_data)

            pagination = payload.get("meta", {}).get("pagination", {})
            total_pages = int(pagination.get("total_pages", 1))
            if page >= total_pages or not page_data:
                break
            page += 1

        return servers

    async def _async_fetch_server_resources(
        self,
        semaphore: asyncio.Semaphore,
        server_id: str,
    ) -> tuple[str | None, PelicanServerResources, bool]:
        """Fetch live resources for a single server, isolating per-server transient errors."""
        async with semaphore:
            try:
                payload = await self._request(
                    "GET", f"/api/client/servers/{server_id}/resources"
                )
            except (PelicanAuthError, PelicanRateLimitError):
                raise
            except PelicanServerConflictError:
                _LOGGER.debug(
                    "Server %s returned HTTP 409 (conflict state); skipping resources",
                    server_id,
                )
                return "offline", PelicanServerResources(), True
            except PelicanApiError as err:
                _LOGGER.warning(
                    "Could not fetch resources for server %s: %s", server_id, err
                )
                return "unknown", PelicanServerResources(), False

        attrs = payload.get("attributes", {}) if isinstance(payload, dict) else {}
        res = attrs.get("resources", {}) if isinstance(attrs, dict) else {}
        raw_state = attrs.get("current_state", "unknown")

        return (
            str(raw_state) if raw_state is not None else "unknown",
            PelicanServerResources(
                cpu_absolute=float(res.get("cpu_absolute", 0.0) or 0.0),
                memory_bytes=int(res.get("memory_bytes", 0) or 0),
                disk_bytes=int(res.get("disk_bytes", 0) or 0),
                network_rx_bytes=int(res.get("network_rx_bytes", 0) or 0),
                network_tx_bytes=int(res.get("network_tx_bytes", 0) or 0),
                disk_io_read_bytes=int(res.get("disk_io_read_bytes", 0) or 0),
                disk_io_write_bytes=int(res.get("disk_io_write_bytes", 0) or 0),
                uptime_ms=int(res.get("uptime", 0) or 0),
            ),
            True,
        )

    async def async_get_servers(
        self, server_type: str = SERVER_TYPE_DEFAULT
    ) -> dict[str, PelicanServerData]:
        """Fetch all servers and their live resource utilization efficiently."""
        raw_servers = await self._async_list_all_servers(server_type=server_type)
        semaphore = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)

        async def _build_server_data(
            srv: dict[str, Any],
        ) -> tuple[str, PelicanServerData] | None:
            srv_attr = srv.get("attributes", {})
            if not isinstance(srv_attr, dict):
                return None

            uid = srv_attr.get("identifier")
            if not uid:
                return None
            uid = str(uid)

            raw_image = str(srv_attr.get("docker_image") or "unknown")
            short_image = raw_image.split("/")[-1] if "/" in raw_image else raw_image
            egg_name = _extract_egg_name(srv_attr, short_image)
            alloc_count, primary_address = _extract_allocations(srv_attr)

            limits = srv_attr.get("limits", {}) or {}
            features = srv_attr.get("feature_limits", {}) or {}
            panel_status = srv_attr.get("status")
            is_suspended = bool(
                srv_attr.get("is_suspended") or panel_status == "suspended"
            )
            is_installing = bool(
                srv_attr.get("is_installing") or panel_status == "installing"
            )
            is_transferring = bool(srv_attr.get("is_transferring"))
            is_node_maintenance = bool(srv_attr.get("is_node_under_maintenance"))

            conflict_state = _conflict_state_from_server(srv_attr)
            if conflict_state is not None:
                raw_state = conflict_state
                resources = PelicanServerResources()
                resources_available = True
            else:
                raw_state_fetched, resources, resources_available = (
                    await self._async_fetch_server_resources(semaphore, uid)
                )
                raw_state = raw_state_fetched or "unknown"

            return (
                uid,
                PelicanServerData(
                    identifier=uid,
                    uuid=str(srv_attr.get("uuid", uid)),
                    name=str(srv_attr.get("name") or uid),
                    node=str(srv_attr.get("node") or "unknown"),
                    is_node_under_maintenance=is_node_maintenance,
                    status=str(panel_status) if panel_status is not None else None,
                    is_suspended=is_suspended,
                    is_installing=is_installing,
                    is_transferring=is_transferring,
                    state=_normalize_state(raw_state),
                    raw_state=raw_state,
                    resources=resources,
                    memory_limit=int(limits.get("memory", 0) or 0),
                    disk_limit=int(limits.get("disk", 0) or 0),
                    cpu_limit=int(limits.get("cpu", 0) or 0),
                    swap_limit=int(limits.get("swap", 0) or 0),
                    backup_limit=int(features.get("backups", 0) or 0),
                    database_limit=int(features.get("databases", 0) or 0),
                    allocation_limit=int(features.get("allocations", 0) or 0),
                    allocations_count=alloc_count,
                    primary_address=primary_address,
                    egg=egg_name,
                    image=short_image,
                    docker_image=raw_image,
                    resources_available=resources_available,
                ),
            )

        results = await asyncio.gather(*(_build_server_data(srv) for srv in raw_servers))
        return {
            uid: server_data
            for item in results
            if item is not None
            for uid, server_data in (item,)
        }

    async def async_send_power(self, server_id: str, signal: str) -> None:
        """Send a power signal (start, stop, restart, kill) to a server."""
        await self._request(
            "POST",
            f"/api/client/servers/{server_id}/power",
            json_data={"signal": signal},
        )

    async def async_send_command(self, server_id: str, command: str) -> None:
        """Send a console command to a running server."""
        await self._request(
            "POST",
            f"/api/client/servers/{server_id}/command",
            json_data={"command": command},
        )
