"""DataUpdateCoordinator for the Google Photos Ambient API integration."""
from __future__ import annotations

import logging
import random
from datetime import timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import GooglePhotosAmbientApiClient
from .const import (
    DOMAIN,
    IMAGE_SELECTION_RANDOM,
    MEDIA_CACHE_TTL,
)

_LOGGER = logging.getLogger(__name__)


class GooglePhotosAmbientCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinator that fetches media items from the Ambient API and keeps
    track of which image is currently selected."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: GooglePhotosAmbientApiClient,
        device_id: str,
        device_name: str,
        update_interval_seconds: int = 300,
    ) -> None:
        """Initialise the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{device_id}",
            update_interval=timedelta(seconds=update_interval_seconds),
        )
        self.client = client
        self.device_id = device_id
        self.device_name = device_name

        # List of AmbientMediaItem dicts returned by the API
        self._media_items: list[dict[str, Any]] = []
        # Time (monotonic seconds) when the list was last fetched
        self._media_items_fetched_at: float = 0.0
        # Index of the currently displayed item
        self._current_index: int = 0

        # User-configurable settings (updated by select entities)
        self.image_selection_mode: str = IMAGE_SELECTION_RANDOM
        self.update_interval_seconds: int = update_interval_seconds

    # ------------------------------------------------------------------
    # DataUpdateCoordinator interface
    # ------------------------------------------------------------------

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch data from the Ambient API.

        This is called on the configured update_interval.  It advances to
        the next media item; the media list itself is re-fetched only when
        the cache TTL has expired.
        """
        try:
            await self._refresh_media_list_if_needed()
        except Exception as exc:  # noqa: BLE001
            raise UpdateFailed(f"Error fetching media items: {exc}") from exc

        if not self._media_items:
            return {}

        self._advance()

        item = self._media_items[self._current_index]
        media_file = item.get("mediaFile", {})
        metadata = media_file.get("mediaFileMetadata", {})

        return {
            "media_item": item,
            "base_url": media_file.get("baseUrl", ""),
            "mime_type": media_file.get("mimeType", "image/jpeg"),
            "width": metadata.get("width", 0),
            "height": metadata.get("height", 0),
            "create_time": item.get("createTime", ""),
            "item_id": item.get("id", ""),
            "media_count": len(self._media_items),
        }

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    async def _refresh_media_list_if_needed(self) -> None:
        """Re-fetch the media list from the Ambient API when the cache TTL
        has elapsed."""
        import time

        now = time.monotonic()
        if self._media_items and (now - self._media_items_fetched_at) < MEDIA_CACHE_TTL:
            return

        _LOGGER.debug(
            "Refreshing Ambient media list for device %s", self.device_id
        )
        self._media_items = await self.client.get_all_media_items(self.device_id)
        self._media_items_fetched_at = now
        _LOGGER.debug(
            "Fetched %d media items for device %s",
            len(self._media_items),
            self.device_id,
        )

    def _advance(self) -> None:
        """Move the current index to the next item according to the selection
        mode."""
        if not self._media_items:
            return

        if self.image_selection_mode == IMAGE_SELECTION_RANDOM:
            self._current_index = random.randrange(len(self._media_items))
        else:
            # Album order – sequential wrap-around
            self._current_index = (self._current_index + 1) % len(self._media_items)

    def next_media(self, mode: str | None = None) -> None:
        """Advance to the next media item (can be called by the service)."""
        if mode is not None:
            self.image_selection_mode = mode
        self._advance()
        # Notify listeners that data has changed without a full API fetch
        self.async_set_updated_data(self._build_current_data())

    def _build_current_data(self) -> dict[str, Any]:
        """Build the data payload from the current item."""
        if not self._media_items:
            return {}

        item = self._media_items[self._current_index]
        media_file = item.get("mediaFile", {})
        metadata = media_file.get("mediaFileMetadata", {})

        return {
            "media_item": item,
            "base_url": media_file.get("baseUrl", ""),
            "mime_type": media_file.get("mimeType", "image/jpeg"),
            "width": metadata.get("width", 0),
            "height": metadata.get("height", 0),
            "create_time": item.get("createTime", ""),
            "item_id": item.get("id", ""),
            "media_count": len(self._media_items),
        }

    def set_update_interval(self, seconds: int) -> None:
        """Update the polling interval and reschedule."""
        self.update_interval = timedelta(seconds=seconds)
        self.update_interval_seconds = seconds
