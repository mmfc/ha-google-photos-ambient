"""Constants for the Google Photos (Ambient API) integration."""

DOMAIN = "google_photos"

# OAuth scope required by the Ambient API
OAUTH2_SCOPE = "https://www.googleapis.com/auth/photosambient.mediaitems"

# Config / entry keys
CONF_DEVICE_ID = "device_id"
CONF_DEVICE_NAME = "device_name"

# Data / coordinator keys
DATA_COORDINATOR = "coordinator"

# Ambient API base URL
AMBIENT_API_BASE = "https://photosambient.googleapis.com/v1"

# How long to cache the media-item list before re-fetching (seconds)
# The Ambient API caps at 240 requests per device per day, so we cache
# aggressively.  3 hours = 28 800 s → max ~8 fetches/day well within limit.
MEDIA_CACHE_TTL = 3 * 60 * 60  # 3 hours

# Image size suffix appended to baseUrl when downloading a photo.
# See https://developers.google.com/photos/ambient/guides/media-items#base-urls
# =w<width>-h<height> restricts to a bounding box; -c crops to fill.
IMAGE_BASE_URL_SUFFIX_TEMPLATE = "=w{width}-h{height}-c"
DEFAULT_IMAGE_WIDTH = 1920
DEFAULT_IMAGE_HEIGHT = 1080

# Update-interval select options (seconds)
UPDATE_INTERVAL_OPTIONS = {
    "Every minute": 60,
    "Every 5 minutes": 5 * 60,
    "Every 15 minutes": 15 * 60,
    "Every 30 minutes": 30 * 60,
    "Every hour": 60 * 60,
}

# Image-selection-mode select options
IMAGE_SELECTION_RANDOM = "Random"
IMAGE_SELECTION_ALBUM_ORDER = "Album order"
IMAGE_SELECTION_OPTIONS = [IMAGE_SELECTION_RANDOM, IMAGE_SELECTION_ALBUM_ORDER]

# Crop-mode select options
CROP_MODE_ORIGINAL = "Original"
CROP_MODE_CROP = "Crop"
CROP_MODE_COMBINE = "Combine images"
CROP_MODE_OPTIONS = [CROP_MODE_ORIGINAL, CROP_MODE_CROP, CROP_MODE_COMBINE]
