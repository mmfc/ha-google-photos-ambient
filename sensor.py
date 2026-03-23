"""Sensor platform for Google Photos (Ambient API)."""
from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_DEVICE_ID, CONF_DEVICE_NAME, DATA_COORDINATOR, DOMAIN
from .coordinator import GooglePhotosAmbientCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Google Photos sensor entities."""
    coordinator: GooglePhotosAmbientCoordinator = hass.data[DOMAIN][entry.entry_id][
        DATA_COORDINATOR
    ]
    device_id: str = entry.data[CONF_DEVICE_ID]
    device_name: str = entry.data.get(CONF_DEVICE_NAME, "Google Photos")

    async_add_entities(
        [
            GooglePhotosItemIdSensor(coordinator, entry, device_id, device_name),
            GooglePhotosCreateTimeSensor(coordinator, entry, device_id, device_name),
            GooglePhotosMediaCountSensor(coordinator, entry, device_id, device_name),
        ]
    )


class _GooglePhotosBaseSensor(
    CoordinatorEntity[GooglePhotosAmbientCoordinator], SensorEntity
):
    """Base class for all Google Photos sensors."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: GooglePhotosAmbientCoordinator,
        entry: ConfigEntry,
        device_id: str,
        device_name: str,
    ) -> None:
        """Initialise the sensor."""
        super().__init__(coordinator)
        self._device_id = device_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            name=device_name,
            manufacturer="Google",
            model="Google Photos Ambient",
        )


class GooglePhotosItemIdSensor(_GooglePhotosBaseSensor):
    """Sensor exposing the ID of the currently displayed media item.

    This replaces the old 'filename' sensor — the Ambient API does not
    provide filenames, but the persistent item ID is still useful for
    automation triggers and Lovelace markdown cards.
    """

    _attr_name = "Item ID"
    _attr_icon = "mdi:identifier"

    def __init__(self, coordinator, entry, device_id, device_name):
        super().__init__(coordinator, entry, device_id, device_name)
        self._attr_unique_id = f"{device_id}_item_id"

    @property
    def native_value(self) -> str | None:
        """Return the current item ID."""
        return (self.coordinator.data or {}).get("item_id")


class GooglePhotosCreateTimeSensor(_GooglePhotosBaseSensor):
    """Sensor exposing the creation timestamp of the current media item."""

    _attr_name = "Creation Timestamp"
    _attr_icon = "mdi:calendar-clock"

    def __init__(self, coordinator, entry, device_id, device_name):
        super().__init__(coordinator, entry, device_id, device_name)
        self._attr_unique_id = f"{device_id}_creation_timestamp"

    @property
    def native_value(self) -> str | None:
        """Return the RFC 3339 creation timestamp of the current item."""
        return (self.coordinator.data or {}).get("create_time")


class GooglePhotosMediaCountSensor(_GooglePhotosBaseSensor):
    """Sensor showing the total number of media items available for this device."""

    _attr_name = "Media Count"
    _attr_icon = "mdi:image-multiple"

    def __init__(self, coordinator, entry, device_id, device_name):
        super().__init__(coordinator, entry, device_id, device_name)
        self._attr_unique_id = f"{device_id}_media_count"

    @property
    def native_value(self) -> int | None:
        """Return the total number of fetched media items."""
        return (self.coordinator.data or {}).get("media_count")
