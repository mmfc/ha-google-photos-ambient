"""Select platform for Google Photos (Ambient API)."""
from __future__ import annotations

import logging

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CONF_DEVICE_ID,
    CONF_DEVICE_NAME,
    CROP_MODE_CROP,
    CROP_MODE_OPTIONS,
    CROP_MODE_ORIGINAL,
    DATA_COORDINATOR,
    DOMAIN,
    IMAGE_SELECTION_OPTIONS,
    IMAGE_SELECTION_RANDOM,
    UPDATE_INTERVAL_OPTIONS,
)
from .coordinator import GooglePhotosAmbientCoordinator

_LOGGER = logging.getLogger(__name__)

_DEFAULT_UPDATE_INTERVAL_LABEL = "Every 5 minutes"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Google Photos select entities."""
    coordinator: GooglePhotosAmbientCoordinator = hass.data[DOMAIN][entry.entry_id][
        DATA_COORDINATOR
    ]
    device_id: str = entry.data[CONF_DEVICE_ID]
    device_name: str = entry.data.get(CONF_DEVICE_NAME, "Google Photos")

    async_add_entities(
        [
            GooglePhotosImageSelectionModeSelect(
                coordinator, entry, device_id, device_name
            ),
            GooglePhotosCropModeSelect(coordinator, entry, device_id, device_name),
            GooglePhotosUpdateIntervalSelect(coordinator, entry, device_id, device_name),
        ]
    )


class _GooglePhotosBaseSelect(
    CoordinatorEntity[GooglePhotosAmbientCoordinator], SelectEntity
):
    """Base class for Google Photos select entities."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: GooglePhotosAmbientCoordinator,
        entry: ConfigEntry,
        device_id: str,
        device_name: str,
    ) -> None:
        super().__init__(coordinator)
        self._device_id = device_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            name=device_name,
            manufacturer="Google",
            model="Google Photos Ambient",
        )


class GooglePhotosImageSelectionModeSelect(_GooglePhotosBaseSelect):
    """Select entity to choose how the next image is picked."""

    _attr_name = "Image Selection Mode"
    _attr_icon = "mdi:shuffle-variant"
    _attr_options = IMAGE_SELECTION_OPTIONS

    def __init__(self, coordinator, entry, device_id, device_name):
        super().__init__(coordinator, entry, device_id, device_name)
        self._attr_unique_id = f"{device_id}_image_selection_mode"
        self._attr_current_option = IMAGE_SELECTION_RANDOM

    @property
    def current_option(self) -> str:
        return self.coordinator.image_selection_mode

    async def async_select_option(self, option: str) -> None:
        """Update the coordinator's selection mode."""
        self.coordinator.image_selection_mode = option
        self.async_write_ha_state()


class GooglePhotosCropModeSelect(_GooglePhotosBaseSelect):
    """Select entity to control how images are cropped."""

    _attr_name = "Crop Mode"
    _attr_icon = "mdi:crop"
    _attr_options = CROP_MODE_OPTIONS

    def __init__(self, coordinator, entry, device_id, device_name):
        super().__init__(coordinator, entry, device_id, device_name)
        self._attr_unique_id = f"{device_id}_crop_mode"
        self._current_crop_mode: str = CROP_MODE_ORIGINAL

    @property
    def current_option(self) -> str:
        return self._current_crop_mode

    async def async_select_option(self, option: str) -> None:
        """Propagate the crop mode to the camera entity."""
        self._current_crop_mode = option

        # Push setting to the camera entity so the next image request uses it
        entity_registry = self.hass.helpers.entity_registry.async_get(self.hass)
        camera_uid = f"{self._device_id}_media"
        camera_entry = entity_registry.async_get_entity_id(
            "camera", DOMAIN, camera_uid
        )
        if camera_entry:
            state = self.hass.states.get(camera_entry)
            if state:
                # Retrieve the actual entity object from the platform
                component = self.hass.data.get("entity_components", {}).get("camera")
                if component:
                    entity = component.get_entity(camera_entry)
                    if entity and hasattr(entity, "crop_mode"):
                        entity.crop_mode = option

        self.async_write_ha_state()


class GooglePhotosUpdateIntervalSelect(_GooglePhotosBaseSelect):
    """Select entity to control how often the image rotates."""

    _attr_name = "Update Interval"
    _attr_icon = "mdi:timer-outline"
    _attr_options = list(UPDATE_INTERVAL_OPTIONS.keys())

    def __init__(self, coordinator, entry, device_id, device_name):
        super().__init__(coordinator, entry, device_id, device_name)
        self._attr_unique_id = f"{device_id}_update_interval"
        # Resolve current coordinator interval back to a label
        current_seconds = coordinator.update_interval_seconds
        self._current_label: str = next(
            (k for k, v in UPDATE_INTERVAL_OPTIONS.items() if v == current_seconds),
            _DEFAULT_UPDATE_INTERVAL_LABEL,
        )

    @property
    def current_option(self) -> str:
        return self._current_label

    async def async_select_option(self, option: str) -> None:
        """Apply the new update interval to the coordinator."""
        seconds = UPDATE_INTERVAL_OPTIONS.get(option)
        if seconds is None:
            _LOGGER.warning("Unknown update interval option: %s", option)
            return
        self._current_label = option
        self.coordinator.set_update_interval(seconds)
        self.async_write_ha_state()
