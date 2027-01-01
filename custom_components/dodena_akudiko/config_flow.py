"""Administrator configuration: global room rules, explicit devices and anchors."""

from __future__ import annotations

from copy import deepcopy
from typing import Any
import uuid

import probatio as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er, selector

from .beacons import IBEACON, IPHONE, MAX_BEACONS, identity
from .const import (AGENT_OPTION, ANNOUNCE_OPTION, DOMAIN, ENERGY_OPTION, LIGHT_SWITCHES_OPTION, LOCATION_USERS_OPTION, OUTPUT_OPTION,
                    READ_DOMAINS, SOURCES_OPTION, SPEECH_OPTION, VOICE_LOG_OPTION)
from .conversation import own_agent, selectable
from .coordinator import anchor_is_valid, pod_is_valid
from .crew import CAPTAIN, FIRST_OFFICER
from .dodena import CHOICES
from .briefing_steps import BriefingSteps
from .building import known_parts, part_entry, part_selector, part_suggestion, rectangles
from .camera_steps import CameraSteps
from .doorbell_steps import DoorbellSteps
from .floor_plan_steps import FloorPlanSteps, decibels, share
from .forecast import suitable
from .meaning_steps import MeaningSteps
from .moods import own_voices
from .location import DECKS, ROOM_CODE, MAX_ROOMS
from .policy import MOST_IN_AREA, Denied, valid_coordinates, valid_deck, valid_rectangle
from .positioning import loss_entry
from .walls import tiles_entry
from .management import LABEL, MAC
from .nina import ANNOUNCE_FROM
from .person_steps import PersonSteps
from .phones import parse_key
from .quiet_time_steps import QuietTimeSteps
from .radio_steps import RadioSteps
from .transit_steps import TransitSteps
from .wake_word_steps import WakeWordSteps

NEW_BEACON = "new"
NEW_IBEACON = "new_ibeacon"
NEW_IPHONE = "new_iphone"
NEW_KINDS = {NEW_BEACON: None, NEW_IBEACON: IBEACON, NEW_IPHONE: IPHONE}


def choices(items: list[tuple[str, str]], *, multiple: bool = False):
    return selector.SelectSelector(selector.SelectSelectorConfig(
        options=[{"value": value, "label": label} for value, label in items],
        multiple=multiple, mode=selector.SelectSelectorMode.DROPDOWN,
    ))


def areas(hass):
    return sorted(((a.id, a.name) for a in ar.async_get(hass).async_list_areas()), key=lambda pair: pair[1].casefold())


def pods(hass):
    return sorted(((d.id, d.name_by_user or d.name or d.id)
                   for d in dr.async_get(hass).devices if pod_is_valid(hass, d.id)),
                  key=lambda pair: pair[1].casefold())


def anchors(hass):
    return sorted(((d.id, d.name_by_user or d.name or d.id)
                   for d in dr.async_get(hass).devices if anchor_is_valid(hass, d.id)),
                  key=lambda pair: pair[1].casefold())


def own_players(hass, devices) -> list[str]:
    """Players of the AKUDIKOs themselves, which are no other loudspeaker."""
    return [entity.entity_id for device in devices for entity in er.async_entries_for_device(er.async_get(hass), device)
            if entity.domain == "media_player"]


def entity_selector(domains, *, multiple=False):
    return selector.EntitySelector(selector.EntitySelectorConfig(domain=list(domains), multiple=multiple))


def deck_selector():
    return choices([(str(deck), f"Deck {deck}") for deck in DECKS])


def deck_suggestion(existing):
    """The selector works with strings; an unknown deck stays empty."""
    return {"deck": str(existing["deck"])} if existing.get("deck") is not None else {}


class AkudikoConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        if user_input is not None:
            return self.async_create_entry(title="DODENA AKUDIKO", data={}, options={
                "private_areas": [], "shared_areas": [], "allowed_entities": [], "pods": {},
            })
        return self.async_show_form(step_id="user", data_schema=vol.Schema({}))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return AkudikoOptionsFlow()


class AkudikoOptionsFlow(PersonSteps, WakeWordSteps, DoorbellSteps, CameraSteps, RadioSteps, BriefingSteps, MeaningSteps, TransitSteps, FloorPlanSteps, QuietTimeSteps, config_entries.OptionsFlow):
    @property
    def current(self):
        return deepcopy(dict(self.config_entry.options))

    async def async_step_init(self, user_input=None):
        return self.async_show_menu(step_id="init", menu_options=["areas", "entities", "meaning", "pod", "remove", "beacon", "calibrate", "anchor", "pi_anchor", "room", "room_list", "wall_list", "anchor_list", "ceilings", "weather", "warnings", "quiet_mode", "voice", "alarm", "crew", "person", "sources", "energy", "transit", "calendar", "reminder", "briefing", "wake_word", "doorbell", "doorbell_devices", "camera", "radio", "night", "dashboard"])

    async def async_step_areas(self, user_input=None):
        options, errors = self.current, {}
        available = areas(self.hass)
        valid = {value for value, _ in available}
        if user_input is not None:
            shared = set(user_input.get("shared_areas", []))
            private = set(user_input.get("private_areas", []))
            if shared & private or not (shared | private) <= valid:
                errors["base"] = "area_overlap"
            else:
                options.update(shared_areas=sorted(shared), private_areas=sorted(private))
                return self.async_create_entry(title="", data=options)
        return self.async_show_form(step_id="areas", errors=errors, data_schema=vol.Schema({
            vol.Optional("shared_areas", default=[a for a in options.get("shared_areas", []) if a in valid]):
                choices(available, multiple=True),
            vol.Optional("private_areas", default=[a for a in options.get("private_areas", []) if a in valid]):
                choices(available, multiple=True),
        }))

    async def async_step_entities(self, user_input=None):
        options, invalid = self.current, []
        if user_input is not None:
            ids = user_input.get("allowed_entities", [])
            blocked = user_input.get("blocked_entities", [])
            domains = user_input.get("automatic_domains", [])
            switches = user_input.get(LIGHT_SWITCHES_OPTION, [])
            registry = er.async_get(self.hass)
            invalid = [i for i in ids + blocked if not (e := registry.async_get(i)) or e.domain not in READ_DOMAINS]
            invalid += [i for i in switches if not (e := registry.async_get(i)) or e.domain != "switch"]
            if not invalid and set(domains) <= READ_DOMAINS:
                options["allowed_entities"] = sorted(set(ids))
                options["blocked_entities"] = sorted(set(blocked))
                options["automatic_domains"] = sorted(set(domains))
                options[LIGHT_SWITCHES_OPTION] = sorted(set(switches))
                return self.async_create_entry(title="", data=options)
            errors = {"base": "invalid_entity"}
        else:
            errors = {}
        return self.async_show_form(step_id="entities", errors=errors,
            description_placeholders={"entities": ", ".join(invalid)}, data_schema=vol.Schema({
            vol.Optional("automatic_domains", default=options.get("automatic_domains", [])):
                choices([(d, d) for d in sorted(READ_DOMAINS)], multiple=True),
            vol.Optional("blocked_entities", default=options.get("blocked_entities", [])):
                entity_selector(sorted(READ_DOMAINS), multiple=True),
            vol.Optional("allowed_entities", default=options.get("allowed_entities", [])):
                entity_selector(sorted(READ_DOMAINS), multiple=True),
            vol.Optional(LIGHT_SWITCHES_OPTION, default=options.get(LIGHT_SWITCHES_OPTION, [])):
                entity_selector(["switch"], multiple=True),
        }))

    async def async_step_pod(self, user_input=None):
        available = pods(self.hass)
        if not available:
            return self.async_abort(reason="no_pods")
        if user_input is not None:
            device_id = user_input["device_id"]
            if pod_is_valid(self.hass, device_id):
                self._pod_id = device_id
                return await self.async_step_pod_details()
        return self.async_show_form(step_id="pod", data_schema=vol.Schema({
            vol.Required("device_id"): choices(available),
        }))

    async def async_step_pod_details(self, user_input=None):
        options, errors = self.current, {}
        pod_id = self._pod_id
        existing = options.get("pods", {}).get(pod_id, {})
        device = dr.async_get(self.hass).async_get(pod_id)
        if not device or not pod_is_valid(self.hass, pod_id):
            return self.async_abort(reason="no_pods")
        classified = (set(options.get("shared_areas", [])) | set(options.get("private_areas", []))) - (
            set(options.get("shared_areas", [])) & set(options.get("private_areas", [])))
        available = [(value, label) for value, label in areas(self.hass) if value in classified]
        if not available:
            return self.async_abort(reason="no_areas")
        if user_input is not None:
            area = user_input["area"]
            try:
                if area not in classified or device.area_id != area or area not in {v for v, _ in available}:
                    raise Denied("area")
                if sum(k != pod_id and p.get("area") == area for k, p in options.get("pods", {}).items()) >= MOST_IN_AREA:
                    raise Denied("area_full")
                geometry = valid_coordinates(user_input["coordinates_known"], user_input["x"],
                                             user_input["y"], user_input["z"], user_input["rssi_offset"])
                options.setdefault("pods", {})[pod_id] = {
                    "area": area, **geometry,
                    "deck": valid_deck(user_input.get("deck")),
                    "show_location": user_input["show_location"],
                    **part_entry(user_input.get("part"), known_parts(options)),
                    **({OUTPUT_OPTION: user_input[OUTPUT_OPTION]} if user_input.get(OUTPUT_OPTION) else {}),
                }
                return self.async_create_entry(title="", data=options)
            except Denied as err:
                errors["base"] = str(err) if str(err) in {"area", "area_full"} else "coordinates"
        coord = existing.get("coordinates") or [0.0, 0.0, 0.0]
        area_default = existing.get("area") or device.area_id
        area_field = vol.Required("area", default=area_default) if area_default in {v for v, _ in available} else vol.Required("area")
        schema = {
            area_field: choices(available),
            vol.Required("coordinates_known", default=bool(existing.get("coordinates"))): bool,
            vol.Required("x", default=coord[0]): vol.Coerce(float),
            vol.Required("y", default=coord[1]): vol.Coerce(float),
            vol.Required("z", default=coord[2]): vol.Coerce(float),
            vol.Required("rssi_offset", default=existing.get("rssi_offset", 0.0)): vol.Coerce(float),
            vol.Optional("deck"): deck_selector(),
            vol.Optional("part"): part_selector(options),
            vol.Required("show_location", default=existing.get("show_location", False)): bool,
            vol.Optional(OUTPUT_OPTION): selector.EntitySelector(selector.EntitySelectorConfig(
                domain="media_player", exclude_entities=own_players(self.hass, options.get("pods", {})))),
        }
        # After an error the entered values stay in the form.
        suggested = user_input if user_input is not None else {
            **deck_suggestion(existing), **part_suggestion(existing), **{key: existing[key] for key in (OUTPUT_OPTION,) if key in existing}}
        return self.async_show_form(step_id="pod_details", errors=errors,
            data_schema=self.add_suggested_values_to_schema(vol.Schema(schema), suggested))

    async def async_step_remove(self, user_input=None):
        options = self.current
        assigned = options.get("pods", {})
        if not assigned:
            return self.async_abort(reason="no_registered_pods")
        if user_input is not None:
            if user_input["device_id"] in assigned and hasattr(self.config_entry, "runtime_data"):
                await self.config_entry.runtime_data.management.release_pod(user_input["device_id"])
            assigned.pop(user_input["device_id"], None)
            return self.async_create_entry(title="", data=options)
        labels = dict(pods(self.hass))
        return self.async_show_form(step_id="remove", data_schema=vol.Schema({
            vol.Required("device_id"): choices([(p, labels.get(p, p)) for p in assigned]),
        }))

    async def async_step_beacon(self, user_input=None):
        """Choose an existing registration or start a new one."""
        beacons = self.current.get("beacons", {})
        if not self.current.get("pods"):
            return self.async_abort(reason="no_registered_pods")
        if user_input is not None:
            selected = user_input["beacon"]
            self._beacon = selected if selected in beacons else None
            self._kind = beacons[selected].get("kind") if self._beacon else NEW_KINDS.get(selected)
            return await self.async_step_beacon_details()
        return self.async_show_form(step_id="beacon", data_schema=vol.Schema({
            vol.Required("beacon", default=NEW_BEACON): selector.SelectSelector(selector.SelectSelectorConfig(
                options=[*NEW_KINDS, *sorted(beacons)], translation_key="beacon",
                mode=selector.SelectSelectorMode.DROPDOWN)),
        }))

    async def async_step_beacon_details(self, user_input=None):
        """Edit one registration; existing values, including calibration, are kept."""
        options, errors = self.current, {}
        beacons = options.setdefault("beacons", {})
        assigned = options.get("pods", {})
        names = dict(pods(self.hass))
        available = [(pod_id, names.get(pod_id, pod_id)) for pod_id in assigned]
        existing = beacons.get(self._beacon, {})
        if user_input is not None:
            label = self._beacon or user_input["label"].strip()
            if self._beacon and not user_input["consent"]:
                beacons.pop(label, None)
                return self.async_create_entry(title="", data=options)
            transmitter = self._transmitter(user_input, existing)
            errors = self._beacon_errors(label, transmitter, user_input, beacons, assigned)
            if not errors:
                beacons[label] = {
                    **transmitter, "owner_pod": user_input["owner_pod"],
                    "alarm_pods": user_input.get("alarm_pods", []), "consent": True,
                    "calibrated": user_input["calibrated"],
                    "reference": user_input["reference"], "exponent": user_input["exponent"],
                    "show_location": user_input["show_location"], "tracker": user_input["tracker"],
                }
                return self.async_create_entry(title="", data=options)
        schema = {} if self._beacon else {vol.Required("label"): str}
        if self._kind == IBEACON:
            schema.update({vol.Required("uuid"): str, vol.Required("major"): vol.Coerce(int),
                           vol.Required("minor"): vol.Coerce(int)})
        elif self._kind == IPHONE:
            schema.update({
                vol.Optional("person"): entity_selector(["person"]),
                vol.Optional("irk") if self._beacon else vol.Required("irk"): selector.TextSelector(
                    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD, autocomplete="off"))})
        else:
            schema[vol.Required("address")] = str
        schema.update({
            vol.Required("owner_pod"): choices(available),
            vol.Optional("alarm_pods", default=[]): choices(available, multiple=True),
            vol.Required("consent", default=False): bool,
            vol.Required("show_location", default=False): bool,
            vol.Required("tracker", default=False): bool,
            vol.Required("calibrated", default=False): bool,
            vol.Required("reference", default=-59.0): vol.Coerce(float),
            vol.Required("exponent", default=2.0): vol.Coerce(float),
        })
        suggested = dict(user_input) if user_input is not None else {
            **existing,
            "alarm_pods": [pod_id for pod_id in existing.get("alarm_pods", []) if pod_id in assigned],
        }
        # The key of an iPhone is never shown, and an entered one does not return into the form.
        suggested.pop("irk", None)
        return self.async_show_form(
            step_id="beacon_details", errors=errors,
            description_placeholders={"beacon": self._beacon or "–"},
            data_schema=self.add_suggested_values_to_schema(vol.Schema(schema), suggested))

    def _transmitter(self, user_input, existing):
        """Identification of the beacon; an empty result is invalid."""
        if self._kind == IPHONE:
            # An empty field keeps the key.
            key = parse_key(entered) if (entered := (user_input.get("irk") or "").strip()) else existing.get("irk")
            person = {"person": user_input["person"]} if user_input.get("person") else {}
            return {"kind": IPHONE, "irk": key, **person} if key else {}
        if self._kind != IBEACON:
            address = user_input["address"].strip().upper().replace("-", ":")
            return {"address": address} if MAC.fullmatch(address) else {}
        try:
            identifier = str(uuid.UUID(user_input["uuid"].strip()))
        except ValueError:
            return {}
        major, minor = user_input["major"], user_input["minor"]
        if not 0 <= major <= 0xFFFF or not 0 <= minor <= 0xFFFF:
            return {}
        return {"kind": IBEACON, "uuid": identifier, "major": major, "minor": minor}

    def _beacon_errors(self, label, transmitter, user_input, beacons, assigned):
        """Report the affected field instead of one general error."""
        errors = {}
        if self._beacon is None and (not LABEL.fullmatch(label) or label in NEW_KINDS or label in beacons):
            errors["label"] = "beacon_label"
        if not transmitter or any(
                identity(b) == identity(transmitter) and other != label for other, b in beacons.items()):
            if self._kind == IBEACON:
                errors["uuid"] = "beacon_ibeacon"
            elif self._kind == IPHONE:
                errors["irk"] = "beacon_irk"
            else:
                errors["address"] = "beacon_address"
        if user_input["owner_pod"] not in assigned or not set(user_input.get("alarm_pods", [])) <= assigned.keys():
            errors["owner_pod"] = "beacon_pod"
        if not user_input["consent"]:
            errors["consent"] = "beacon_consent"
        if not -100 <= user_input["reference"] <= -20:
            errors["reference"] = "beacon_reference"
        if not 1.5 <= user_input["exponent"] <= 5:
            errors["exponent"] = "beacon_exponent"
        if self._beacon is None and len(beacons) >= MAX_BEACONS:
            errors["base"] = "beacon_limit"
        return errors

    async def async_step_calibrate(self, user_input=None):
        """Take the reference level from a measurement at a distance of 1 m."""
        options, errors = self.current, {}
        beacons = options.get("beacons", {})
        assigned = options.get("pods", {})
        if not assigned:
            return self.async_abort(reason="no_registered_pods")
        if not beacons:
            return self.async_abort(reason="no_beacons")
        if user_input is not None:
            label, pod_id = user_input["beacon"], user_input["device_id"]
            reference = self.config_entry.runtime_data.management.reference_level(pod_id, label)
            if reference is None:
                errors["base"] = "no_measurement"
            elif not -100 <= reference <= -20:
                errors["base"] = "beacon_reference"
            else:
                beacons[label].update(calibrated=True, reference=reference)
                return self.async_create_entry(title="", data=options)
        names = dict(pods(self.hass))
        return self.async_show_form(step_id="calibrate", errors=errors, data_schema=self.add_suggested_values_to_schema(
            vol.Schema({
                vol.Required("beacon"): choices([(label, label) for label in sorted(beacons)]),
                vol.Required("device_id"): choices([(pod_id, names.get(pod_id, pod_id)) for pod_id in assigned]),
            }), user_input or {}))

    async def async_step_anchor(self, user_input=None):
        """Select another ESPHome device that measures beacons, e.g. a scale."""
        available, assigned = dict(anchors(self.hass)), self.current.get("anchors", {})
        # An unavailable anchor stays selectable, so that it can be removed.
        available |= {anchor: anchor for anchor in assigned if anchor not in available}
        if not available:
            return self.async_abort(reason="no_anchors")
        if user_input is not None:
            self._pod_id = user_input["device_id"]
            return await self.async_step_anchor_details()
        return self.async_show_form(step_id="anchor", data_schema=vol.Schema({
            vol.Required("device_id"): choices(list(available.items())),
        }))

    async def async_step_anchor_details(self, user_input=None):
        options, errors, anchor = self.current, {}, self._pod_id
        existing = options.get("anchors", {}).get(anchor, {})
        device = dr.async_get(self.hass).async_get(anchor)
        available = areas(self.hass)
        if not available:
            return self.async_abort(reason="no_areas")
        if user_input is not None:
            if not user_input["enabled"]:
                if existing:
                    await self.config_entry.runtime_data.management.release_anchor(anchor)
                    options["anchors"].pop(anchor)
                return self.async_create_entry(title="", data=options)
            try:
                if not anchor_is_valid(self.hass, anchor) or user_input["area"] not in dict(available):
                    raise Denied("anchor")
                geometry = valid_coordinates(user_input["coordinates_known"], user_input["x"],
                                             user_input["y"], user_input["z"], user_input["rssi_offset"])
                options.setdefault("anchors", {})[anchor] = {
                    "area": user_input["area"], **geometry, "deck": valid_deck(user_input.get("deck")),
                    **part_entry(user_input.get("part"), known_parts(options))}
                return self.async_create_entry(title="", data=options)
            except Denied as err:
                errors["base"] = "anchor_device" if str(err) == "anchor" else "coordinates"
        coord = existing.get("coordinates") or [0.0, 0.0, 0.0]
        area = existing.get("area") or (device.area_id if device else None)
        area_field = vol.Required("area", default=area) if area in dict(available) else vol.Required("area")
        schema = vol.Schema({
            vol.Required("enabled", default=True): bool,
            area_field: choices(available),
            vol.Required("coordinates_known", default=bool(existing.get("coordinates"))): bool,
            vol.Required("x", default=coord[0]): vol.Coerce(float),
            vol.Required("y", default=coord[1]): vol.Coerce(float),
            vol.Required("z", default=coord[2]): vol.Coerce(float),
            vol.Required("rssi_offset", default=existing.get("rssi_offset", 0.0)): vol.Coerce(float),
            vol.Optional("deck"): deck_selector(),
            vol.Optional("part"): part_selector(options),
        })
        suggested = user_input if user_input is not None else {**deck_suggestion(existing), **part_suggestion(existing)}
        return self.async_show_form(step_id="anchor_details", errors=errors,
                                    data_schema=self.add_suggested_values_to_schema(schema, suggested))

    async def async_step_pi_anchor(self,user_input=None):
        options=self.current
        existing=options.get("pi_anchor",{})
        available=areas(self.hass)
        errors={}
        if user_input is not None:
            if not user_input["enabled"]:
                options.pop("pi_anchor",None)
                return self.async_create_entry(title="",data=options)
            try:
                source=user_input.get("source","").strip()
                area=user_input["area"]
                if not source or area not in dict(available):
                    raise Denied("source")
                if "bluetooth" not in self.hass.config.components:
                    raise Denied("bluetooth")
                from homeassistant.components import bluetooth
                scanners=bluetooth.async_current_scanners(self.hass)
                if source not in {scanner.source for scanner in scanners}:
                    raise Denied("source")
                geometry=valid_coordinates(user_input["coordinates_known"],user_input["x"],user_input["y"],user_input["z"],user_input["rssi_offset"])
                options["pi_anchor"]={"source":source,"area":area,**geometry,"deck":valid_deck(user_input.get("deck")),
                                      **part_entry(user_input.get("part"),known_parts(options))}
                return self.async_create_entry(title="",data=options)
            except (Denied,ValueError,TypeError):
                errors["base"]="anchor_invalid"
        coords=existing.get("coordinates") or [0,0,0]
        if not available:
            return self.async_abort(reason="no_areas")
        scanners=[]
        if "bluetooth" in self.hass.config.components:
            from homeassistant.components import bluetooth
            scanners=[(s.source,s.source) for s in bluetooth.async_current_scanners(self.hass)]
        # Free text fallback permits disabling even when scanner is unavailable.
        if existing.get("source") and existing["source"] not in dict(scanners):
            scanners.append((existing["source"],existing["source"]+" (offline)"))
        source_field=choices(scanners) if scanners else str
        source_key=vol.Optional("source",default=existing["source"]) if existing.get("source") else vol.Optional("source")
        return self.async_show_form(step_id="pi_anchor",errors=errors,data_schema=self.add_suggested_values_to_schema(vol.Schema({
            vol.Required("enabled",default=bool(existing)):bool,
            source_key:source_field,
            vol.Optional("area",default=existing.get("area",available[0][0])):choices(available),
            vol.Required("coordinates_known",default=bool(existing.get("coordinates"))):bool,
            vol.Required("x",default=coords[0]):vol.Coerce(float),
            vol.Required("y",default=coords[1]):vol.Coerce(float),
            vol.Required("z",default=coords[2]):vol.Coerce(float),
            vol.Required("rssi_offset",default=existing.get("rssi_offset",0.0)):vol.Coerce(float),
            vol.Optional("deck"):deck_selector(),
            vol.Optional("part"):part_selector(options),
        }),{**deck_suggestion(existing),**part_suggestion(existing)}))

    async def async_step_room(self, user_input=None):
        """Choose the room whose outline is entered for the location display."""
        available = areas(self.hass)
        if not available:
            return self.async_abort(reason="no_areas")
        if user_input is not None and user_input["area"] in dict(available):
            self._area = user_input["area"]
            return await self.async_step_room_details()
        drawn = self.current.get("rooms", {})
        return self.async_show_form(step_id="room", data_schema=vol.Schema({
            vol.Required("area"): choices([(a, f"{name} (Deck {drawn[a]['deck']})" if a in drawn else name)
                                           for a, name in available]),
        }))

    async def async_step_room_details(self, user_input=None):
        """Rectangle of one room in the coordinate system of the anchors."""
        options, errors = self.current, {}
        rooms = options.setdefault("rooms", {})
        existing = rooms.get(self._area, {})
        name = dict(areas(self.hass)).get(self._area, "")
        if user_input is not None:
            if user_input["remove"]:
                rooms.pop(self._area, None)
                return self.async_create_entry(title="", data=options)
            code = user_input["code"].strip().upper()
            if not ROOM_CODE.fullmatch(code):
                errors["code"] = "room_code"
            if not existing and sum(len(rectangles(room)) for room in rooms.values()) >= MAX_ROOMS:
                errors["base"] = "room_limit"
            try:
                room = {"deck": valid_deck(user_input["deck"]), "code": code,
                        **valid_rectangle(*(user_input[k] for k in ("x", "y", "width", "depth"))),
                        **loss_entry(user_input.get("floor_loss")), **tiles_entry(user_input.get("tiles")),
                        **part_entry(user_input.get("part"), known_parts(options))}
                if existing.get("more"):
                    room["more"] = existing["more"]
            except Denied:
                errors["base"] = "room_outline"
            if not errors:
                rooms[self._area] = room
                return self.async_create_entry(title="", data=options)
        suggested = user_input or {"code": name[:8].strip().upper(), **existing, **deck_suggestion(existing)}
        return self.async_show_form(step_id="room_details", errors=errors, description_placeholders={"room": name},
            data_schema=self.add_suggested_values_to_schema(vol.Schema({
                vol.Required("deck"): deck_selector(),
                vol.Required("code"): str,
                vol.Required("x"): vol.Coerce(float),
                vol.Required("y"): vol.Coerce(float),
                vol.Required("width"): vol.Coerce(float),
                vol.Required("depth"): vol.Coerce(float),
                vol.Optional("floor_loss"): decibels(),
                vol.Optional("tiles"): share(),
                vol.Optional("part"): part_selector(options),
                vol.Required("remove", default=False): bool,
            }), suggested))

    async def async_step_weather(self, user_input=None):
        """Source of the weather page on all pods; an empty field removes it."""
        options, errors = self.current, {}
        if user_input is not None:
            source = user_input.get("weather")
            if source and not suitable(self.hass.states.get(source)):
                errors["weather"] = "weather_source"
            else:
                options["weather"] = source or ""
                return self.async_create_entry(title="", data=options)
        suggested = user_input if user_input is not None else {"weather": options.get("weather") or None}
        return self.async_show_form(step_id="weather", errors=errors, data_schema=self.add_suggested_values_to_schema(
            vol.Schema({vol.Optional("weather"): entity_selector(["weather"])}), suggested))

    async def async_step_warnings(self, user_input=None):
        """Severity from which a new warning opens the page and plays a tone."""
        options = self.current
        if user_input is not None:
            options[ANNOUNCE_OPTION] = user_input[ANNOUNCE_OPTION]
            return self.async_create_entry(title="", data=options)
        return self.async_show_form(step_id="warnings", data_schema=vol.Schema({
            vol.Required(ANNOUNCE_OPTION, default=options.get(ANNOUNCE_OPTION, ANNOUNCE_FROM[0])):
                selector.SelectSelector(selector.SelectSelectorConfig(
                    options=list(ANNOUNCE_FROM), translation_key="severity",
                    mode=selector.SelectSelectorMode.DROPDOWN)),
        }))

    async def async_step_crew(self, user_input=None):
        """Beacons of the persons who may control the red alert by voice."""
        options = self.current
        beacons = sorted(label for label, config in options.get("beacons", {}).items() if config.get("consent"))
        if not beacons:
            return self.async_abort(reason="no_beacons")
        if user_input is not None:
            options.update({key: sorted(user_input.get(key, [])) for key in (CAPTAIN, FIRST_OFFICER)})
            return self.async_create_entry(title="", data=options)
        return self.async_show_form(step_id="crew", data_schema=vol.Schema({
            vol.Optional(key, default=[label for label in options.get(key, []) if label in beacons]):
                choices([(label, label) for label in beacons], multiple=True)
            for key in (CAPTAIN, FIRST_OFFICER)}))

    async def async_step_sources(self, user_input=None):
        """DODENA integrations that may be asked by voice."""
        options, known = self.current, [key for key, _ in CHOICES]
        if user_input is not None:
            options[SOURCES_OPTION] = [key for key in known if key in user_input.get(SOURCES_OPTION, [])]
            return self.async_create_entry(title="", data=options)
        return self.async_show_form(step_id="sources", data_schema=vol.Schema({
            vol.Optional(SOURCES_OPTION, default=[key for key in options.get(SOURCES_OPTION, known) if key in known]):
                choices(CHOICES, multiple=True)}))

    async def async_step_energy(self, user_input=None):
        """Whether the energy dashboard may be asked by voice."""
        options = self.current
        if user_input is not None:
            options[ENERGY_OPTION] = user_input[ENERGY_OPTION]
            return self.async_create_entry(title="", data=options)
        return self.async_show_form(step_id="energy", data_schema=vol.Schema({
            vol.Required(ENERGY_OPTION, default=options.get(ENERGY_OPTION, True)): bool}))

    async def async_step_dashboard(self, user_input=None):
        """Users who see the location card in addition to the administrators."""
        options = self.current
        users = sorted(((user.id, user.name or user.id) for user in await self.hass.auth.async_get_users()
                        if user.is_active and not user.system_generated and not user.is_admin),
                       key=lambda pair: pair[1].casefold())
        if user_input is not None:
            options[LOCATION_USERS_OPTION] = sorted(user_input.get(LOCATION_USERS_OPTION, []))
            return self.async_create_entry(title="", data=options)
        known = {value for value, _ in users}
        return self.async_show_form(step_id="dashboard", data_schema=vol.Schema({
            vol.Optional(LOCATION_USERS_OPTION, default=[u for u in options.get(LOCATION_USERS_OPTION, []) if u in known]):
                choices(users, multiple=True)}))

    async def async_step_voice(self, user_input=None):
        """Language model for everything the AKUDIKO agent does not answer itself."""
        options, errors = self.current, {}
        if user_input is not None:
            agent = user_input.get(AGENT_OPTION)
            if agent and not selectable(self.hass, agent):
                errors[AGENT_OPTION] = "agent_invalid"
            else:
                options[AGENT_OPTION] = agent or ""
                options[VOICE_LOG_OPTION] = user_input.get(VOICE_LOG_OPTION, False)
                options[SPEECH_OPTION] = user_input.get(SPEECH_OPTION) or ""
                return self.async_create_entry(title="", data=options)
        suggested = user_input if user_input is not None else {AGENT_OPTION: options.get(AGENT_OPTION) or None,
                                                              SPEECH_OPTION: options.get(SPEECH_OPTION) or None,
                                                              VOICE_LOG_OPTION: options.get(VOICE_LOG_OPTION, False)}
        excluded = [agent for agent in (own_agent(self.hass), "conversation.home_assistant") if agent]
        return self.async_show_form(step_id="voice", errors=errors, data_schema=self.add_suggested_values_to_schema(
            vol.Schema({vol.Optional(AGENT_OPTION): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="conversation", exclude_entities=excluded)),
                        vol.Optional(SPEECH_OPTION): selector.EntitySelector(
                            selector.EntitySelectorConfig(domain="tts", exclude_entities=own_voices(self.hass))),
                        vol.Optional(VOICE_LOG_OPTION, default=False): bool}), suggested))

    async def async_step_alarm(self,user_input=None):
        options=self.current
        errors={}
        if user_input is not None:
            sources=user_input.get("smoke_sources",[])
            lights=user_input.get("alarm_lights",[])
            registry=er.async_get(self.hass)
            if all((e:=registry.async_get(i)) and e.domain=="light" for i in lights) and all(
                (st:=self.hass.states.get(i)) and st.domain=="binary_sensor" and st.attributes.get("device_class")=="smoke" for i in sources):
                options.update(smoke_sources=sources,alarm_lights=lights)
                return self.async_create_entry(title="",data=options)
            errors["base"]="alarm_invalid"
        smoke=selector.EntitySelector(selector.EntitySelectorConfig(domain=["binary_sensor"],device_class=["smoke"],multiple=True))
        return self.async_show_form(step_id="alarm",errors=errors,data_schema=vol.Schema({
            vol.Optional("smoke_sources",default=options.get("smoke_sources",[])):smoke,
            vol.Optional("alarm_lights",default=options.get("alarm_lights",[])):entity_selector(["light"],multiple=True),
        }))
