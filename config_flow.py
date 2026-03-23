"""Config flow for Google Photos (Ambient API) integration."""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers import config_entry_oauth2_flow
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import GooglePhotosAmbientApiClient
from .const import (
    CONF_DEVICE_ID,
    CONF_DEVICE_NAME,
    DOMAIN,
    OAUTH2_SCOPE,
    UPDATE_INTERVAL_OPTIONS,
)

_LOGGER = logging.getLogger(__name__)

_DEFAULT_DEVICE_NAME = "Home Assistant"


class GooglePhotosAmbientFlowHandler(
    config_entry_oauth2_flow.AbstractOAuth2FlowHandler,
    domain=DOMAIN,
):
    """Handle the OAuth2 config flow for the Google Photos Ambient API."""

    DOMAIN = DOMAIN
    VERSION = 1

    def __init__(self) -> None:
        """Initialise the flow."""
        super().__init__()
        self._device_name: str = _DEFAULT_DEVICE_NAME

    @property
    def logger(self) -> logging.Logger:
        return _LOGGER

    @property
    def extra_authorize_data(self) -> dict[str, str]:
        """Add the required scope and force account selection on every auth."""
        return {
            "scope": OAUTH2_SCOPE,
            "access_type": "offline",
            "prompt": "consent select_account",
        }

    async def async_oauth_create_entry(self, data: dict[str, Any]) -> Any:
        """OAuth token obtained — ask the user for a device display name."""
        # Stash the token data, we need it after the next step
        self._token_data = data
        return await self.async_step_device_name()

    async def async_step_device_name(
        self, user_input: dict[str, Any] | None = None
    ) -> Any:
        """Ask the user what display name to give the ambient device."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self._device_name = user_input[CONF_NAME].strip() or _DEFAULT_DEVICE_NAME

            # Create the device via the Ambient API
            try:
                token = self._token_data["token"]["access_token"]
                session = async_get_clientsession(self.hass)
                client = GooglePhotosAmbientApiClient(session, token)
                device = await client.create_device(self._device_name)
                device_id: str = device["id"]
                settings_uri: str = device.get("settingsUri", "")
            except Exception as exc:  # noqa: BLE001
                _LOGGER.exception("Failed to create ambient device: %s", exc)
                errors["base"] = "cannot_create_device"
            else:
                entry_data = {
                    **self._token_data,
                    CONF_DEVICE_ID: device_id,
                    CONF_DEVICE_NAME: self._device_name,
                }
                await self.async_set_unique_id(device_id)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=self._device_name,
                    data=entry_data,
                    description_placeholders={
                        "settings_uri": settings_uri,
                    },
                )

        return self.async_show_form(
            step_id="device_name",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_NAME, default=_DEFAULT_DEVICE_NAME
                    ): str,
                }
            ),
            description_placeholders={
                "ambient_docs_url": (
                    "https://developers.google.com/photos/ambient/guides/get-started"
                )
            },
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> "OptionsFlowHandler":
        """Return the options flow handler."""
        return OptionsFlowHandler(config_entry)


class OptionsFlowHandler(config_entries.OptionsFlow):
    """Options flow — lets the user rename the device."""

    def __init__(self, config_entry: ConfigEntry) -> None:
        """Initialise."""
        self.config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> Any:
        """Show the options form."""
        errors: dict[str, str] = {}
        current_name: str = self.config_entry.data.get(
            CONF_DEVICE_NAME, _DEFAULT_DEVICE_NAME
        )
        current_interval: str = next(
            (
                k
                for k, v in UPDATE_INTERVAL_OPTIONS.items()
                if v
                == self.config_entry.options.get("update_interval_seconds", 300)
            ),
            "Every 5 minutes",
        )

        if user_input is not None:
            new_name = user_input[CONF_NAME].strip() or current_name
            interval_label = user_input["update_interval"]
            interval_seconds = UPDATE_INTERVAL_OPTIONS[interval_label]

            if new_name != current_name:
                try:
                    # Rename the device via the API so Google Photos app reflects it
                    from homeassistant.helpers.aiohttp_client import (
                        async_get_clientsession,
                    )
                    from homeassistant.helpers import (
                        config_entry_oauth2_flow as oauth_flow,
                    )

                    implementation = (
                        await oauth_flow.async_get_implementations(
                            self.hass, DOMAIN
                        )
                    ).get("google_photos")

                    # Retrieve a fresh token via the stored session
                    oauth_session = config_entry_oauth2_flow.OAuth2Session(
                        self.hass, self.config_entry, implementation
                    )
                    await oauth_session.async_ensure_token_valid()
                    token = self.config_entry.data["token"]["access_token"]
                    session = async_get_clientsession(self.hass)
                    client = GooglePhotosAmbientApiClient(session, token)
                    device_id = self.config_entry.data[CONF_DEVICE_ID]
                    await client.patch_device(device_id, new_name)
                except Exception as exc:  # noqa: BLE001
                    _LOGGER.exception("Failed to rename device: %s", exc)
                    errors["base"] = "cannot_rename_device"

            if not errors:
                self.hass.config_entries.async_update_entry(
                    self.config_entry,
                    data={**self.config_entry.data, CONF_DEVICE_NAME: new_name},
                )
                return self.async_create_entry(
                    title=new_name,
                    data={"update_interval_seconds": interval_seconds},
                )

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_NAME, default=current_name): str,
                    vol.Required(
                        "update_interval", default=current_interval
                    ): vol.In(list(UPDATE_INTERVAL_OPTIONS.keys())),
                }
            ),
            errors=errors,
        )
