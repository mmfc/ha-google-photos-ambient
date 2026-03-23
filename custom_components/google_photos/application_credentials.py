"""Application credentials for Google Photos (Ambient API)."""
from homeassistant.components.application_credentials import AuthorizationServer

from .const import OAUTH2_SCOPE


async def async_get_authorization_server(hass):
    """Return the authorization server for the Ambient API."""
    return AuthorizationServer(
        authorize_url="https://accounts.google.com/o/oauth2/v2/auth",
        token_url="https://oauth2.googleapis.com/token",
    )


async def async_get_description_placeholders(hass):
    """Return description placeholders for the credentials dialog."""
    return {
        "oauth_consent_url": (
            "https://console.cloud.google.com/apis/credentials/consent"
        ),
        "more_info_url": (
            "https://developers.google.com/photos/ambient/guides/configure-your-app"
        ),
        "scope": OAUTH2_SCOPE,
    }
