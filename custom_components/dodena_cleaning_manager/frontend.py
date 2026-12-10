"""Serve only the bundled, read-only Lovelace JavaScript resource."""
from pathlib import Path
from homeassistant.components.http import StaticPathConfig

CARD_URL = '/dodena_cleaning_manager/dodena-cleaning-card.js'


async def register_card(hass):
    await hass.http.async_register_static_paths([
        StaticPathConfig(CARD_URL, str(Path(__file__).parent / 'frontend' / 'dodena-cleaning-card.js'), False),
    ])
