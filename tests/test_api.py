"""Unit tests for the Pelican Panel API client."""

from __future__ import annotations

import asyncio
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from typing import Any

# Load const.py and api.py directly without requiring homeassistant installed
COMPONENT_DIR = (
    Path(__file__).resolve().parents[1] / "custom_components" / "pelican_panel"
)


def _load_package_modules() -> tuple[Any, Any]:
    pkg_name = "pelican_panel_testpkg"
    pkg = types.ModuleType(pkg_name)
    pkg.__path__ = [str(COMPONENT_DIR)]
    sys.modules[pkg_name] = pkg

    const_spec = importlib.util.spec_from_file_location(
        f"{pkg_name}.const", COMPONENT_DIR / "const.py"
    )
    assert const_spec and const_spec.loader
    const_mod = importlib.util.module_from_spec(const_spec)
    sys.modules[f"{pkg_name}.const"] = const_mod
    const_spec.loader.exec_module(const_mod)

    api_spec = importlib.util.spec_from_file_location(
        f"{pkg_name}.api", COMPONENT_DIR / "api.py"
    )
    assert api_spec and api_spec.loader
    api_mod = importlib.util.module_from_spec(api_spec)
    sys.modules[f"{pkg_name}.api"] = api_mod
    api_spec.loader.exec_module(api_mod)
    return const_mod, api_mod


const_mod, api_mod = _load_package_modules()


class _FakeResponse:
    def __init__(
        self,
        status: int = 200,
        payload: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.status = status
        self._payload = payload
        self.headers = headers or {}

    async def __aenter__(self) -> _FakeResponse:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    async def json(self) -> Any:
        if self._payload is None:
            raise ValueError("No JSON payload")
        return self._payload


class _FakeSession:
    def __init__(self, handler: Any) -> None:
        self._handler = handler
        self.calls: list[tuple[str, str, dict[str, Any] | None, dict[str, Any] | None]] = []

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
        timeout: Any = None,
    ) -> _FakeResponse:
        self.calls.append((method, url, params, json))
        return self._handler(method, url, params, json)


class TestPelicanApiClient(unittest.IsolatedAsyncioTestCase):
    """Test PelicanApiClient behavior against Pelican Panel API responses."""

    async def test_get_account_success(self) -> None:
        def handler(method: str, url: str, params: Any, json_data: Any) -> _FakeResponse:
            self.assertEqual(method, "GET")
            self.assertEqual(url, "https://panel.example.test/api/client/account")
            return _FakeResponse(
                200,
                {
                    "object": "user",
                    "attributes": {
                        "uuid": "user-uuid-123",
                        "username": "testuser",
                        "email": "user@example.test",
                        "root_admin": True,
                    },
                },
            )

        session = _FakeSession(handler)
        client = api_mod.PelicanApiClient(
            session, "https://panel.example.test/", "dummy_test_token"
        )
        account = await client.async_get_account()
        self.assertEqual(account.uuid, "user-uuid-123")
        self.assertEqual(account.username, "testuser")
        self.assertTrue(account.root_admin)

    async def test_auth_error_raises_pelican_auth_error(self) -> None:
        session = _FakeSession(lambda *_: _FakeResponse(401, {"errors": []}))
        client = api_mod.PelicanApiClient(
            session, "https://panel.example.test", "invalid_test_token"
        )
        with self.assertRaises(api_mod.PelicanAuthError):
            await client.async_get_account()

    async def test_rate_limit_parses_retry_after(self) -> None:
        session = _FakeSession(
            lambda *_: _FakeResponse(429, {}, headers={"Retry-After": "45"})
        )
        client = api_mod.PelicanApiClient(
            session, "https://panel.example.test", "dummy_test_token"
        )
        with self.assertRaises(api_mod.PelicanRateLimitError) as ctx:
            await client.async_get_servers()
        self.assertEqual(ctx.exception.retry_after, 45)

    async def test_pagination_single_list_call_and_conflict_precheck(self) -> None:
        def handler(method: str, url: str, params: Any, json_data: Any) -> _FakeResponse:
            if url == "https://panel.example.test/api/client" and params["page"] == 1:
                self.assertEqual(params["include"], "egg")
                self.assertEqual(params["per_page"], 100)
                return _FakeResponse(
                    200,
                    {
                        "data": [
                            {
                                "attributes": {
                                    "identifier": "srv00001",
                                    "uuid": "full-uuid-1",
                                    "name": "Minecraft",
                                    "node": "node-eu-1",
                                    "is_node_under_maintenance": False,
                                    "status": None,
                                    "is_suspended": False,
                                    "is_installing": False,
                                    "is_transferring": False,
                                    "docker_image": "ghcr.io/pelican-eggs/yolks:java_21",
                                    "limits": {"memory": 4096, "disk": 10240, "cpu": 200, "swap": 0},
                                    "feature_limits": {"backups": 5, "databases": 2, "allocations": 3},
                                    "relationships": {
                                        "egg": {
                                            "object": "egg",
                                            "attributes": {"uuid": "egg-1", "name": "Paper"},
                                        },
                                        "allocations": {
                                            "object": "list",
                                            "data": [
                                                {
                                                    "attributes": {
                                                        "ip": "192.0.2.10",
                                                        "ip_alias": "mc.example.test",
                                                        "port": 25565,
                                                        "is_default": True,
                                                    }
                                                },
                                                {
                                                    "attributes": {
                                                        "ip": "192.0.2.10",
                                                        "ip_alias": None,
                                                        "port": 25566,
                                                        "is_default": False,
                                                    }
                                                },
                                            ],
                                        },
                                    },
                                }
                            }
                        ],
                        "meta": {"pagination": {"current_page": 1, "total_pages": 2}},
                    },
                )

            if url == "https://panel.example.test/api/client" and params["page"] == 2:
                return _FakeResponse(
                    200,
                    {
                        "data": [
                            {
                                "attributes": {
                                    "identifier": "srv00002",
                                    "uuid": "full-uuid-2",
                                    "name": "Suspended Server",
                                    "node": "node-eu-2",
                                    "is_node_under_maintenance": False,
                                    "status": "suspended",
                                    "is_suspended": True,
                                    "is_installing": False,
                                    "is_transferring": False,
                                    "docker_image": "python:3.12",
                                    "limits": {"memory": 0, "disk": 0, "cpu": 0, "swap": 0},
                                    "feature_limits": {"backups": 0, "databases": 0, "allocations": 1},
                                    "relationships": {"allocations": {"data": []}},
                                }
                            }
                        ],
                        "meta": {"pagination": {"current_page": 2, "total_pages": 2}},
                    },
                )

            if url == "https://panel.example.test/api/client/servers/srv00001/resources":
                return _FakeResponse(
                    200,
                    {
                        "attributes": {
                            "current_state": "running",
                            "is_suspended": False,
                            "resources": {
                                "cpu_absolute": 34.56,
                                "memory_bytes": 1073741824,
                                "disk_bytes": 2147483648,
                                "network_rx_bytes": 10485760,
                                "network_tx_bytes": 5242880,
                                "disk_io_read_bytes": 4096,
                                "disk_io_write_bytes": 8192,
                                "uptime": 3665000,
                            },
                        }
                    },
                )

            raise AssertionError(f"Unexpected request: {method} {url}")

        session = _FakeSession(handler)
        client = api_mod.PelicanApiClient(
            session, "https://panel.example.test", "dummy_test_token"
        )
        servers = await client.async_get_servers()

        # Verify: 2 paginated list calls + 1 resources call ONLY (srv00002 skipped via pre-check,
        # and ZERO extra /servers/{uid}?include=egg,allocations calls!)
        self.assertEqual(len(session.calls), 3)
        self.assertEqual(set(servers.keys()), {"srv00001", "srv00002"})

        s1 = servers["srv00001"]
        self.assertEqual(s1.name, "Minecraft")
        self.assertEqual(s1.state, "running")
        self.assertEqual(s1.egg, "Paper")
        self.assertEqual(s1.image, "yolks:java_21")
        self.assertEqual(s1.allocations_count, 2)
        self.assertEqual(s1.primary_address, "mc.example.test:25565")
        self.assertEqual(s1.resources.memory_bytes, 1073741824)
        self.assertEqual(s1.resources.disk_io_write_bytes, 8192)
        self.assertEqual(s1.resources.uptime_ms, 3665000)

        s2 = servers["srv00002"]
        self.assertEqual(s2.state, "suspended")
        self.assertTrue(s2.is_suspended)
        self.assertEqual(s2.egg, "python:3.12")
        self.assertEqual(s2.memory_limit, 0)

    async def test_single_server_resource_error_does_not_break_others(self) -> None:
        def handler(method: str, url: str, params: Any, json_data: Any) -> _FakeResponse:
            if url == "https://panel.example.test/api/client":
                return _FakeResponse(
                    200,
                    {
                        "data": [
                            {"attributes": {"identifier": "good0001", "name": "Good"}},
                            {"attributes": {"identifier": "bad00002", "name": "Bad Node"}},
                        ],
                        "meta": {"pagination": {"current_page": 1, "total_pages": 1}},
                    },
                )
            if url.endswith("/good0001/resources"):
                return _FakeResponse(
                    200,
                    {"attributes": {"current_state": "running", "resources": {"cpu_absolute": 5.0}}},
                )
            if url.endswith("/bad00002/resources"):
                return _FakeResponse(502, {})
            raise AssertionError(f"Unexpected URL: {url}")

        session = _FakeSession(handler)
        client = api_mod.PelicanApiClient(
            session, "https://panel.example.test", "dummy_test_token"
        )
        servers = await client.async_get_servers()

        self.assertTrue(servers["good0001"].resources_available)
        self.assertEqual(servers["good0001"].state, "running")
        self.assertFalse(servers["bad00002"].resources_available)
        self.assertEqual(servers["bad00002"].state, "unknown")

    async def test_power_and_command_requests(self) -> None:
        session = _FakeSession(lambda *_: _FakeResponse(204, None))
        client = api_mod.PelicanApiClient(
            session, "https://panel.example.test", "dummy_test_token"
        )
        await client.async_send_power("srv00001", "restart")
        await client.async_send_command("srv00001", "say hello")

        self.assertEqual(
            session.calls[0],
            (
                "POST",
                "https://panel.example.test/api/client/servers/srv00001/power",
                None,
                {"signal": "restart"},
            ),
        )
        self.assertEqual(
            session.calls[1],
            (
                "POST",
                "https://panel.example.test/api/client/servers/srv00001/command",
                None,
                {"command": "say hello"},
            ),
        )


if __name__ == "__main__":
    unittest.main()
