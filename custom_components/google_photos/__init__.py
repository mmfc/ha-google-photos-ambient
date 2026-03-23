"""Google Photos (Ambient API) integration for Home Assistant."""
from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import config_entry_oauth2_flow
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import GooglePhotosAmbientApiClient
from .const import (
    CONF_DEVICE_ID,
    CONF_DEVICE_NAME,
    DATA_COORDINATOR,
    DOMAIN,
    IMAGE_SELECTION_OPTIONS,
    UPDATE_INTERVAL_OPTIONS,
)
from .coordinator import GooglePhotosAmbientCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS = ["camera", "sensor", "select"]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Google Photos (Ambient API) from a config entry."""

    # ------------------------------------------------------------------
    # Build an OAuth2 session and obtain a fresh access token
    # ------------------------------------------------------------------
    implementation = await config_entry_oauth2_flow.async_get_config_entry_implementation(
        hass, entry
    )
    oauth_session = config_entry_oauth2_flow.OAuth2Session(hass, entry, implementation)
    await oauth_session.async_ensure_token_valid()

    token = entry.data["token"]["access_token"]
    session = async_get_clientsession(hass)
    client = GooglePhotosAmbientApiClient(session, token)

    # ------------------------------------------------------------------
    # Create the coordinator
    # ------------------------------------------------------------------
    device_id: str = entry.data[CONF_DEVICE_ID]
    device_name: str = entry.data.get(CONF_DEVICE_NAME, "Home Assistant")
    update_interval_seconds: int = entry.options.get("update_interval_seconds", 300)

    coordinator = GooglePhotosAmbientCoordinator(
        hass,
        client=client,
        device_id=device_id,
        device_name=device_name,
        update_interval_seconds=update_interval_seconds,
    )

    # Perform the initial refresh so entities have data immediately
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {
        DATA_COORDINATOR: coordinator,
    }

    # ------------------------------------------------------------------
    # Forward to platform setup
    # ------------------------------------------------------------------
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # ------------------------------------------------------------------
    # Register the next_media service
    # ------------------------------------------------------------------
    async def handle_next_media(call: ServiceCall) -> None:
        """Handle the google_photos.next_media service call."""
        entity_id: str | None = call.data.get("entity_id")
        mode: str | None = call.data.get("mode")

        if mode and mode not in IMAGE_SELECTION_OPTIONS:
            _LOGGER.warning(
                "next_media: unknown mode '%s'. Valid options: %s",
                mode,
                IMAGE_SELECTION_OPTIONS,
            )
            return

        # Find matching coordinator(s) by entity_id prefix
        for _entry_id, data in hass.data[DOMAIN].items():
            coord: GooglePhotosAmbientCoordinator = data[DATA_COORDINATOR]
            # If no entity_id filter, advance all; otherwise match by device name
            if entity_id is None or coord.device_id in (entity_id or ""):
                coord.next_media(mode)

    if not hass.services.has_service(DOMAIN, "next_media"):
        hass.services.async_register(DOMAIN, "next_media", handle_next_media)

    # Update coordinator when options change (e.g. poll interval)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))

    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Handle options updates."""
    coordinator: GooglePhotosAmbientCoordinator = hass.data[DOMAIN][entry.entry_id][
        DATA_COORDINATOR
    ]
    new_interval = entry.options.get("update_interval_seconds", 300)
    coordinator.set_update_interval(new_interval)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)

    # Remove the service if no more entries remain
    if not hass.data.get(DOMAIN):
        hass.services.async_remove(DOMAIN, "next_media")

    return unload_ok
