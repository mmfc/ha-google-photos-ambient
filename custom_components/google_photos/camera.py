"""Camera platform for Google Photos (Ambient API)."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.camera import Camera, CameraEntityFeature
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CONF_DEVICE_ID,
    CONF_DEVICE_NAME,
    CROP_MODE_COMBINE,
    CROP_MODE_CROP,
    CROP_MODE_ORIGINAL,
    DATA_COORDINATOR,
    DEFAULT_IMAGE_HEIGHT,
    DEFAULT_IMAGE_WIDTH,
    DOMAIN,
)
from .coordinator import GooglePhotosAmbientCoordinator

_LOGGER = logging.getLogger(__name__)

# Suffix parameters for the Ambient API base URL.
# =w<W>-h<H>       → fit within bounding box, preserve aspect ratio
# =w<W>-h<H>-c     → crop to fill bounding box exactly
_SUFFIX_FIT = "=w{width}-h{height}"
_SUFFIX_CROP = "=w{width}-h{height}-c"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Google Photos camera entity."""
    coordinator: GooglePhotosAmbientCoordinator = hass.data[DOMAIN][entry.entry_id][
        DATA_COORDINATOR
    ]
    async_add_entities([GooglePhotosAmbientCamera(coordinator, entry)], True)


class GooglePhotosAmbientCamera(
    CoordinatorEntity[GooglePhotosAmbientCoordinator], Camera
):
    """Camera entity that displays images from the Google Photos Ambient API."""

    _attr_has_entity_name = True
    _attr_name = "Media"
    _attr_supported_features = CameraEntityFeature(0)
    _attr_is_recording = False
    _attr_is_streaming = False

    def __init__(
        self,
        coordinator: GooglePhotosAmbientCoordinator,
        entry: ConfigEntry,
    ) -> None:
        """Initialise the camera."""
        CoordinatorEntity.__init__(self, coordinator)
        Camera.__init__(self)

        self._entry = entry
        self._device_id: str = entry.data[CONF_DEVICE_ID]
        self._device_name: str = entry.data.get(CONF_DEVICE_NAME, "Google Photos")

        # These are kept in sync by the select entity via crop_mode property
        self._crop_mode: str = CROP_MODE_ORIGINAL
        self._image_width: int = DEFAULT_IMAGE_WIDTH
        self._image_height: int = DEFAULT_IMAGE_HEIGHT

        self._cached_image: bytes | None = None
        self._cached_url: str = ""

        self._attr_unique_id = f"{self._device_id}_media"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, self._device_id)},
            name=self._device_name,
            manufacturer="Google",
            model="Google Photos Ambient",
        )

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def crop_mode(self) -> str:
        """Return the current crop mode (read by select entity)."""
        return self._crop_mode

    @crop_mode.setter
    def crop_mode(self, value: str) -> None:
        self._crop_mode = value

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return additional state attributes."""
        data = self.coordinator.data or {}
        attrs: dict[str, Any] = {
            "item_id": data.get("item_id", ""),
            "create_time": data.get("create_time", ""),
            "media_count": data.get("media_count", 0),
            "device_id": self._device_id,
            "crop_mode": self._crop_mode,
        }
        # Include pixel dimensions when available
        w = data.get("width")
        h = data.get("height")
        if w and h:
            attrs["width"] = w
            attrs["height"] = h
        return attrs

    # ------------------------------------------------------------------
    # Image fetching
    # ------------------------------------------------------------------

    def _build_image_url(self, base_url: str) -> str:
        """Append Ambient API sizing parameters to base_url."""
        if not base_url:
            return ""

        w = self._image_width
        h = self._image_height

        if self._crop_mode == CROP_MODE_CROP:
            return base_url + _SUFFIX_CROP.format(width=w, height=h)

        if self._crop_mode == CROP_MODE_COMBINE:
            # "Combine" heuristic: if we have portrait images on a landscape
            # view we request half the width so two can sit side by side.
            data = self.coordinator.data or {}
            img_w = data.get("width", w)
            img_h = data.get("height", h)
            if img_h and img_w:
                portrait = img_h > img_w
                landscape_view = h < w
                if portrait and landscape_view:
                    w = w // 2
            return base_url + _SUFFIX_FIT.format(width=w, height=h)

        # CROP_MODE_ORIGINAL — fit within bounding box, no crop
        return base_url + _SUFFIX_FIT.format(width=w, height=h)

    async def async_camera_image(
        self,
        width: int | None = None,
        height: int | None = None,
    ) -> bytes | None:
        """Return the current camera image as bytes."""
        if width:
            self._image_width = width
        if height:
            self._image_height = height

        data = self.coordinator.data or {}
        base_url: str = data.get("base_url", "")

        if not base_url:
            _LOGGER.debug("No base_url available yet for device %s", self._device_id)
            return self._cached_image

        url = self._build_image_url(base_url)

        # Return cache if URL unchanged
        if url == self._cached_url and self._cached_image:
            return self._cached_image

        try:
            session = async_get_clientsession(self.hass)
            async with session.get(url) as resp:
                resp.raise_for_status()
                self._cached_image = await resp.read()
                self._cached_url = url
        except Exception as exc:  # noqa: BLE001
            _LOGGER.error(
                "Failed to fetch image from Ambient API for device %s: %s",
                self._device_id,
                exc,
            )
            return self._cached_image

        return self._cached_image
