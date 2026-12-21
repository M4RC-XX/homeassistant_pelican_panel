"""Config flow, reauth, reconfigure, and options flow for Pelican Panel."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any
from urllib.parse import urlparse

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import (
    PelicanAccount,
    PelicanApiClient,
    PelicanApiError,
    PelicanAuthError,
    PelicanConnectionError,
)
from .const import (
    CONF_API_KEY,
    CONF_PANEL_URL,
    CONF_SERVER_TYPE,
    CONF_UPDATE_INTERVAL,
    CONF_VERIFY_SSL,
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
    MAX_UPDATE_INTERVAL,
    MIN_UPDATE_INTERVAL,
    SERVER_TYPE_DEFAULT,
    SERVER_TYPES,
)

_LOGGER = logging.getLogger(__name__)


def _normalize_url(raw_url: str) -> str | None:
    """Validate and normalize a Pelican Panel URL."""
    url = raw_url.strip().rstrip("/")
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None
    return url


async def _async_validate_connection(
    hass: HomeAssistant,
    panel_url: str,
    api_key: str,
    verify_ssl: bool = True,
) -> PelicanAccount:
    """Validate URL and API key by fetching the Pelican account details."""
    session = async_get_clientsession(hass, verify_ssl=verify_ssl)
    client = PelicanApiClient(session, panel_url, api_key)
    return await client.async_get_account()


class PelicanConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Pelican Panel."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> PelicanOptionsFlow:
        """Return the options flow handler."""
        return PelicanOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial user setup step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            normalized_url = _normalize_url(user_input[CONF_PANEL_URL])
            api_key = user_input[CONF_API_KEY].strip()
            verify_ssl = bool(user_input.get(CONF_VERIFY_SSL, True))

            if not normalized_url:
                errors[CONF_PANEL_URL] = "invalid_url"
            elif not api_key:
                errors[CONF_API_KEY] = "invalid_auth"
            else:
                try:
                    account = await _async_validate_connection(
                        self.hass, normalized_url, api_key, verify_ssl=verify_ssl
                    )
                except PelicanAuthError:
                    errors["base"] = "invalid_auth"
                except PelicanConnectionError:
                    errors["base"] = "cannot_connect"
                except PelicanApiError:
                    errors["base"] = "cannot_connect"
                except Exception:
                    _LOGGER.exception("Unexpected error during Pelican Panel setup")
                    errors["base"] = "unknown"
                else:
                    unique_id = (
                        f"{normalized_url.lower()}::{account.uuid}"
                        if account.uuid
                        else normalized_url.lower()
                    )
                    await self.async_set_unique_id(unique_id)
                    self._abort_if_unique_id_configured()

                    title = (
                        f"Pelican Panel ({account.username})"
                        if account.username
                        else "Pelican Panel"
                    )
                    return self.async_create_entry(
                        title=title,
                        data={
                            CONF_PANEL_URL: normalized_url,
                            CONF_API_KEY: api_key,
                        },
                        options={
                            CONF_UPDATE_INTERVAL: DEFAULT_UPDATE_INTERVAL,
                            CONF_SERVER_TYPE: SERVER_TYPE_DEFAULT,
                            CONF_VERIFY_SSL: verify_ssl,
                        },
                    )

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_PANEL_URL,
                    default=(user_input or {}).get(CONF_PANEL_URL, ""),
                ): TextSelector(TextSelectorConfig(type=TextSelectorType.URL)),
                vol.Required(CONF_API_KEY): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.PASSWORD)
                ),
                vol.Optional(
                    CONF_VERIFY_SSL,
                    default=(user_input or {}).get(CONF_VERIFY_SSL, True),
                ): BooleanSelector(),
            }
        )

        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Handle re-authentication when the API key is rejected or expired."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm and validate a new API key during re-authentication."""
        reauth_entry = self._get_reauth_entry()
        panel_url = str(reauth_entry.data[CONF_PANEL_URL]).strip().rstrip("/")
        verify_ssl = bool(reauth_entry.options.get(CONF_VERIFY_SSL, True))
        errors: dict[str, str] = {}

        if user_input is not None:
            api_key = user_input[CONF_API_KEY].strip()
            if not api_key:
                errors[CONF_API_KEY] = "invalid_auth"
            else:
                try:
                    await _async_validate_connection(
                        self.hass, panel_url, api_key, verify_ssl=verify_ssl
                    )
                except PelicanAuthError:
                    errors["base"] = "invalid_auth"
                except PelicanConnectionError:
                    errors["base"] = "cannot_connect"
                except PelicanApiError:
                    errors["base"] = "cannot_connect"
                except Exception:
                    _LOGGER.exception("Unexpected error during Pelican Panel reauth")
                    errors["base"] = "unknown"
                else:
                    return self.async_update_reload_and_abort(
                        reauth_entry,
                        data_updates={CONF_API_KEY: api_key},
                    )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_API_KEY): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.PASSWORD)
                    ),
                }
            ),
            description_placeholders={"panel_url": panel_url},
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Allow updating Panel URL and API key without losing entities or history."""
        reconfigure_entry = self._get_reconfigure_entry()
        verify_ssl = bool(reconfigure_entry.options.get(CONF_VERIFY_SSL, True))
        errors: dict[str, str] = {}

        if user_input is not None:
            normalized_url = _normalize_url(user_input[CONF_PANEL_URL])
            api_key = user_input[CONF_API_KEY].strip()

            if not normalized_url:
                errors[CONF_PANEL_URL] = "invalid_url"
            elif not api_key:
                errors[CONF_API_KEY] = "invalid_auth"
            else:
                try:
                    await _async_validate_connection(
                        self.hass, normalized_url, api_key, verify_ssl=verify_ssl
                    )
                except PelicanAuthError:
                    errors["base"] = "invalid_auth"
                except PelicanConnectionError:
                    errors["base"] = "cannot_connect"
                except PelicanApiError:
                    errors["base"] = "cannot_connect"
                except Exception:
                    _LOGGER.exception(
                        "Unexpected error during Pelican Panel reconfiguration"
                    )
                    errors["base"] = "unknown"
                else:
                    return self.async_update_reload_and_abort(
                        reconfigure_entry,
                        data_updates={
                            CONF_PANEL_URL: normalized_url,
                            CONF_API_KEY: api_key,
                        },
                    )

        default_url = (
            user_input[CONF_PANEL_URL]
            if user_input is not None
            else str(reconfigure_entry.data.get(CONF_PANEL_URL, ""))
        )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_PANEL_URL, default=default_url): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.URL)
                    ),
                    vol.Required(CONF_API_KEY): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.PASSWORD)
                    ),
                }
            ),
            errors=errors,
        )


class PelicanOptionsFlow(OptionsFlowWithReload):
    """Handle Pelican Panel runtime options with automatic reload."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the integration options."""
        if user_input is not None:
            return self.async_create_entry(
                data={
                    CONF_UPDATE_INTERVAL: int(user_input[CONF_UPDATE_INTERVAL]),
                    CONF_SERVER_TYPE: str(user_input[CONF_SERVER_TYPE]),
                    CONF_VERIFY_SSL: bool(user_input[CONF_VERIFY_SSL]),
                }
            )

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_UPDATE_INTERVAL,
                    default=self.config_entry.options.get(
                        CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL
                    ),
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=MIN_UPDATE_INTERVAL,
                        max=MAX_UPDATE_INTERVAL,
                        step=1,
                        mode=NumberSelectorMode.BOX,
                        unit_of_measurement="s",
                    )
                ),
                vol.Required(
                    CONF_SERVER_TYPE,
                    default=self.config_entry.options.get(
                        CONF_SERVER_TYPE, SERVER_TYPE_DEFAULT
                    ),
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=list(SERVER_TYPES),
                        translation_key="server_type",
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Required(
                    CONF_VERIFY_SSL,
                    default=self.config_entry.options.get(CONF_VERIFY_SSL, True),
                ): BooleanSelector(),
            }
        )

        return self.async_show_form(step_id="init", data_schema=schema)
