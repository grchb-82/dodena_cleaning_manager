"""Static assets and lifecycle of the native KATHARCH sidebar panel."""
import logging
from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN, NAME

_LOGGER = logging.getLogger(__name__)
ASSET_ROOT = f'/{DOMAIN}'
ASSET_REVISION = '0.2.1-katharch'
CARD_URL = f'{ASSET_ROOT}/dodena-cleaning-card.js'
PANEL_URL = f'{ASSET_ROOT}/katharch-panel.js?v={ASSET_REVISION}'
PANEL_PATH = 'dodena-katharch'
PANEL_ELEMENT = 'dodena-katharch-panel'
PANEL_OWNER = f'{DOMAIN}_panel_owner'


async def register_card(hass):
    """Expose only the bundled, explicitly selected static files."""
    root = Path(__file__).parent
    assets = (
        ('dodena-cleaning-card.js', 'frontend/dodena-cleaning-card.js'),
        ('katharch-panel.js', 'frontend/katharch-panel.js'),
        ('katharch-panel.css', 'frontend/katharch-panel.css'),
        ('katharch-access.js', 'frontend/katharch-access.js'),
        ('katharch-map.js', 'frontend/katharch-map.js'),
        ('brand/icon.png', 'brand/icon.png'),
        ('brand/dark_icon.png', 'brand/dark_icon.png'),
    )
    await hass.http.async_register_static_paths([
        StaticPathConfig(f'{ASSET_ROOT}/{url}', str(root / path), False)
        for url, path in assets
    ])


async def register_panel(hass, entry):
    """Only register for the loaded entry; never replace another HA panel."""
    if hass.data.get(PANEL_OWNER) == entry.entry_id and frontend.async_panel_exists(hass, PANEL_PATH):
        return
    if frontend.async_panel_exists(hass, PANEL_PATH):
        _LOGGER.warning('Sidebar path %s is already occupied; KATHARCH panel not registered', PANEL_PATH)
        return
    try:
        # Bind the panel to the exact registry identity rather than a guessed
        # German/English entity ID. Missing/disabled registration stays read-only.
        plan_id = er.async_get(hass).async_get_entity_id(
            'sensor', DOMAIN, f'{entry.entry_id}_manager_cleaning_plan')
        await panel_custom.async_register_panel(
            hass, webcomponent_name=PANEL_ELEMENT, frontend_url_path=PANEL_PATH,
            sidebar_title=NAME, sidebar_icon='mdi:robot-vacuum',
            module_url=PANEL_URL, require_admin=False, embed_iframe=False,
            # Keep HA's native options flow reachable via the configure button.
            config={'plan_entity': plan_id},
        )
    except Exception:
        # The panel is optional presentation. A UI conflict must not prevent
        # monitoring or recovery of an active robot batch.
        _LOGGER.exception('Unable to register the KATHARCH sidebar panel')
        return
    hass.data[PANEL_OWNER] = entry.entry_id


def remove_panel(hass, entry):
    """Remove only a panel successfully registered for this config entry."""
    if hass.data.get(PANEL_OWNER) != entry.entry_id:
        return
    if frontend.async_panel_exists(hass, PANEL_PATH):
        frontend.async_remove_panel(hass, PANEL_PATH)
    hass.data.pop(PANEL_OWNER, None)
