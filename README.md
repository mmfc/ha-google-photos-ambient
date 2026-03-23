# Google Photos Integration for Home Assistant (Ambient API)

> **This is a community fork** of [Daanoz/ha-google-photos](https://github.com/Daanoz/ha-google-photos),
> rewritten to use the **Google Photos Ambient API** after Google deprecated the
> Photos Library API on March 31 2025.

---

## ⚠️ Important: Album selection has moved to the Google Photos app

The old integration let you pick albums during Home Assistant setup.
The Ambient API works differently:

1. Home Assistant registers itself as an **ambient display device** in your Google Photos account.
2. You then open the **Google Photos app** (Android/iOS) → **Devices** and choose which albums or collections to show on that device.
3. Home Assistant polls the Ambient API and rotates through whatever you selected.

This is a deliberate design decision by Google — the API does not allow third-party apps to browse or pick albums programmatically.

---

## What is created

For the single registered device the integration creates:

| Platform | Name | Description |
|---|---|---|
| `camera` | `media` | The currently selected image. |
| `sensor` | `item_id` | Persistent ID of the current media item. |
| `sensor` | `creation_timestamp` | RFC 3339 timestamp of when the photo was taken. |
| `sensor` | `media_count` | Total number of media items available. |
| `select` | `image_selection_mode` | `Random` or `Album order`. |
| `select` | `crop_mode` | `Original`, `Crop`, or `Combine images`. |
| `select` | `update_interval` | How often the image changes (1 min → 1 hour). |

---

## Installation

### HACS (recommended)

1. Add this repository as a custom repository in HACS.
2. Install **Google Photos**.
3. Restart Home Assistant.

### Manual

1. Copy `custom_components/google_photos/` into your HA `custom_components/` directory.
2. Restart Home Assistant.

---

## Configuration

### Step 1 — Google Cloud Console

1. Go to the [Google Cloud Console](https://console.cloud.google.com/) and create or select a project.
2. Enable the **Photos Ambient API** (search for it in the API library).
3. Configure an **OAuth consent screen** (External, Production).
4. Create an **OAuth 2.0 Client ID** of type *Web application*.
5. Add `https://my.home-assistant.io/redirect/oauth` as an authorised redirect URI.
6. Note the **Client ID** and **Client Secret**.

### Step 2 — Home Assistant

1. Go to **Settings → Devices & Services → Add Integration** and search for **Google Photos**.
2. Enter your **Client ID** and **Client Secret** when prompted.
3. Authenticate with your Google account.
4. Give the device a display name (e.g. `Living Room Frame`). This is what appears in the Google Photos app.

### Step 3 — Select your photos (in the Google Photos app)

1. Open the **Google Photos** app on Android or iOS.
2. Tap your profile picture → **Photos settings** → **Ambient display** (or **Devices**).
3. Find the device you just named and tap it to select albums/collections.

Once sources are configured, Home Assistant will start rotating through them automatically.

---

## API rate limits

The Ambient API allows **240 requests per device per day** for `mediaItems.list`.
The integration caches the media list for **3 hours** by default, which keeps daily
API consumption well within limits (maximum ~8 fetches/day).

The media item list is shared across all coordinator refreshes; only the
displayed image URL changes on each update.

---

## Service: `google_photos.next_media`

Force-advance to the next image without waiting for the update interval.

```yaml
service: google_photos.next_media
data:
  entity_id: camera.google_photos_living_room_frame_media
  mode: Random   # Optional: "Random" or "Album order"
```

If `entity_id` is omitted, all Google Photos cameras advance simultaneously.

---

## Dashboard examples

### Picture-entity card

```yaml
type: picture-entity
entity: camera.google_photos_living_room_frame_media
show_state: false
show_name: false
camera_view: auto
aspect_ratio: "16:9"
tap_action:
  action: call-service
  service: google_photos.next_media
  data:
    mode: Random
  target:
    entity_id: camera.google_photos_living_room_frame_media
```

### Lovelace Wallpanel screensaver

```yaml
wallpanel:
  enabled: true
  hide_toolbar: true
  hide_sidebar: true
  fullscreen: true
  image_fit: cover
  image_url: "media-entity://camera.google_photos_living_room_frame_media"
```

---

## Crop modes

| Mode | Description |
|---|---|
| **Original** | Scales the image to fit within the requested area, preserving aspect ratio. |
| **Crop** | Crops the image to fill the requested area exactly. |
| **Combine images** | Combines two portrait images side-by-side on a landscape view to minimise wasted pixels. |

---

## Debug logging

```yaml
logger:
  default: info
  logs:
    custom_components.google_photos: debug
```

---

## FAQ

### The camera shows nothing after setup

After registering the device you **must** open the Google Photos app and select
at least one media source for your device. Until then the API returns a
`FAILED_PRECONDITION` error and no images are available.

### How do I change which albums are shown?

Open the Google Photos app → Devices → select your device → change the sources.
There is no way to do this from within Home Assistant.

### How do I change the credentials?

Go to **Settings → Devices & Services**, click the three-dot menu on the
Google Photos card → **Delete**, then re-add the integration.

### The `item_id` sensor replaced the `filename` sensor

The Ambient API does not expose original filenames. The `item_id` is a
persistent identifier for each photo which can be used in automations or
Markdown cards.
