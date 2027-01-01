"""Options for the quiet mode: where it applies, and when."""
import probatio as vol
from homeassistant.helpers import device_registry as dr, selector

from .const import QUIET_OPTION

ENTITY_DOMAINS = ["binary_sensor", "input_boolean", "schedule", "switch"]


class QuietTimeSteps:
    """Part of the options flow."""

    async def async_step_quiet_mode(self, user_input=None):
        options, errors = self.current, {}
        registry = dr.async_get(self.hass)
        names = {pod: (device.name_by_user or device.name or pod) if (device := registry.async_get(pod)) else pod
                 for pod in options.get("pods", {})}
        if not names:
            return self.async_abort(reason="no_pods")
        if user_input is not None:
            begin, end, entity = (user_input.get(key) for key in ("from", "to", "entity"))
            chosen = [pod for pod in names if pod in user_input.get("devices", [])]
            if bool(begin) != bool(end) or begin and begin == end:
                errors["to"] = "quiet_hours"
            elif chosen and not begin and not entity:
                errors["base"] = "quiet_when"
            else:
                options[QUIET_OPTION] = {"devices": chosen, "from": begin, "to": end, "entity": entity}
                return self.async_create_entry(title="", data=options)
        stored = options.get(QUIET_OPTION, {})
        suggested = user_input if user_input is not None else {
            **{key: value for key, value in stored.items() if value}, "devices": [pod for pod in stored.get("devices", []) if pod in names]}
        return self.async_show_form(step_id="quiet_mode", errors=errors, data_schema=self.add_suggested_values_to_schema(vol.Schema({
            vol.Optional("devices"): selector.SelectSelector(selector.SelectSelectorConfig(
                options=[{"value": pod, "label": name} for pod, name in sorted(names.items(), key=lambda pair: pair[1].casefold())],
                multiple=True, mode=selector.SelectSelectorMode.LIST)),
            vol.Optional("from"): selector.TimeSelector(),
            vol.Optional("to"): selector.TimeSelector(),
            vol.Optional("entity"): selector.EntitySelector(selector.EntitySelectorConfig(domain=ENTITY_DOMAINS)),
        }), suggested))
