"""Google Photos Ambient API client."""
from __future__ import annotations

import logging
import uuid
from typing import Any

from aiohttp import ClientSession

_LOGGER = logging.getLogger(__name__)

AMBIENT_API_BASE = "https://photosambient.googleapis.com/v1"
AMBIENT_SCOPE = "https://www.googleapis.com/auth/photosambient.mediaitems"


class GooglePhotosAmbientApiClient:
    """Client for the Google Photos Ambient API."""

    def __init__(self, session: ClientSession, token: str) -> None:
        """Initialise the client."""
        self._session = session
        self._token = token

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
        }

    # ------------------------------------------------------------------
    # Device management
    # ------------------------------------------------------------------

    async def create_device(self, display_name: str) -> dict[str, Any]:
        """Create an ambient device in the user's Google Photos account.

        Returns the AmbientDevice resource on success.
        Raises on HTTP error.
        """
        request_id = str(uuid.uuid4())
        url = f"{AMBIENT_API_BASE}/devices"
        payload = {"displayName": display_name}
        async with self._session.post(
            url,
            headers=self._headers(),
            json=payload,
            params={"requestId": request_id},
        ) as resp:
            resp.raise_for_status()
            return await resp.json()

    async def get_device(self, device_id: str) -> dict[str, Any]:
        """Retrieve information about a specific device."""
        url = f"{AMBIENT_API_BASE}/devices/{device_id}"
        async with self._session.get(url, headers=self._headers()) as resp:
            resp.raise_for_status()
            return await resp.json()

    async def delete_device(self, device_id: str) -> None:
        """Remove a device from the user's Google Photos account."""
        url = f"{AMBIENT_API_BASE}/devices/{device_id}"
        async with self._session.delete(url, headers=self._headers()) as resp:
            resp.raise_for_status()

    async def patch_device(
        self, device_id: str, display_name: str
    ) -> dict[str, Any]:
        """Update the display name of a device."""
        url = f"{AMBIENT_API_BASE}/devices/{device_id}"
        payload = {"displayName": display_name}
        async with self._session.patch(
            url,
            headers=self._headers(),
            json=payload,
            params={"updateMask": "displayName"},
        ) as resp:
            resp.raise_for_status()
            return await resp.json()

    # ------------------------------------------------------------------
    # Media items
    # ------------------------------------------------------------------

    async def list_media_items(
        self,
        device_id: str,
        page_size: int = 50,
        page_token: str | None = None,
        media_source_id: str | None = None,
    ) -> dict[str, Any]:
        """Return a curated list of ambient media items for the given device.

        Args:
            device_id: The unique identifier of the ambient device.
            page_size: Max number of items to return (1-100).
            page_token: Token for pagination from a previous call.
            media_source_id: If set, restricts results to a single source.
                             Omit this to get the full ambient curated set.

        Returns:
            Dict with keys ``mediaItems`` (list of AmbientMediaItem) and
            optionally ``nextPageToken``.
        """
        params: dict[str, Any] = {
            "deviceId": device_id,
            "pageSize": min(max(1, page_size), 100),
        }
        if page_token:
            params["pageToken"] = page_token
        if media_source_id:
            params["mediaSourceId"] = media_source_id

        url = f"{AMBIENT_API_BASE}/mediaItems"
        async with self._session.get(
            url, headers=self._headers(), params=params
        ) as resp:
            resp.raise_for_status()
            return await resp.json()

    async def get_all_media_items(
        self,
        device_id: str,
        media_source_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """Fetch all pages of media items and return as a flat list.

        Note: The Ambient API limits callers to 240 requests per device per day,
        so this method should be used sparingly and its result cached.
        """
        items: list[dict[str, Any]] = []
        page_token: str | None = None

        while True:
            response = await self.list_media_items(
                device_id=device_id,
                page_size=100,
                page_token=page_token,
                media_source_id=media_source_id,
            )
            page_items = response.get("mediaItems", [])
            items.extend(page_items)

            page_token = response.get("nextPageToken")
            # The API may omit nextPageToken even when more pages exist,
            # so stop when we get an empty page or no token.
            if not page_token or not page_items:
                break

        return items
