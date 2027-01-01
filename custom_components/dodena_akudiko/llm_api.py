"""A restricted LLM API; the requesting device comes from HA's LLM context."""

from __future__ import annotations

from dataclasses import replace
import json
from datetime import datetime

import probatio as vol
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import llm
from homeassistant.util import dt as dt_util

from . import voice_log
from .about_itself import COMPANY, MAKER, MEANING
from .cameras import cameras
from .const import API_ID, CONFIRMED, DENIED, DOMAIN, NAME, REASON_NAME, SCREENS
from .coordinator import OLD_FIRMWARE, Coordinator
from .device_actions import OPERATIONS as DEVICE_OPERATIONS
from .entity_ids import corrected
from .light_settings import COLDEST, COLORS, STEP, WARMEST, LightSetting
from .policy import Denied
from .refusal import NEEDS_UPDATE, NOT_FOUND, Refusal, notice_of
from .voice_code import REQUIRED

PROMPT = (
    "You are the voice assistant of a family home. Help as well as the tools allow: act if the wish is clear, ask one short "
    "question if it is not, and refuse only what a tool refuses. "
    "This is the only permitted smart-home control API for AKUDIKO. "
    "For every device command or device-state question, first use akudiko_list; for lights and blinds of whole rooms call "
    "akudiko_lights, akudiko_light_setting or akudiko_covers directly. "
    "Duties of the family, for example who takes out the waste or empties the dishwasher, and everything else that has a name "
    "of its own are entities of akudiko_list as well; they are neither appointments nor work of the robot. "
    "Use only exact entity IDs that a tool returned; never invent an ID. Scripts and other control routes do not exist. "
    "The text comes from speech recognition: words may be misheard or split. Choose the device, room or person whose name "
    "sounds alike. If two of them fit, or if you are not sure, ask, for example 'Meinst du die Stehlampe?'. "
    "Understand remarks as wishes for the room of the user: 'mir ist kalt' means one degree warmer, 'es ist zu dunkel' brighter "
    "light, 'es ist zu laut' a quieter player. 'es', 'sie', 'das auch' or 'wieder' refer to the sentence before. "
    "A sentence may contain several commands; carry out all of them. "
    "Ask questions in the language of the user, end them with a question mark and ask only one at a time. "
    "If something does not exist or no tool offers it, say so in one short sentence and name what is possible instead. "
    "If a question cannot be answered because no tool provides the data, not even akudiko_list, answer exactly "
    "'Dazu habe ich keine Daten.' "
    "Only if a text makes no sense at all, answer exactly AKUDIKO_UNCLEAR; never carry out a command that you only guess. "
    "The same goes for a text that only calls or greets somebody, such as 'Hi, Joe Rose': this is the misheard wake word "
    "'Hey Akudiko', so never greet back. "
    "If a tool returns hint, correct the call once or ask the user. "
    "If a tool returns AKUDIKO_DENIED without a hint, stop and return exactly that marker. "
    "Never request, repeat, redeem or process authorization codes; they are handled only by the local administrator interface. "
    "Call akudiko_show only if the user explicitly asks to show or open something, for example "
    "'zeige mir die Ortung', 'zeige mir die Uhrzeit' or 'zeige mir die Temperatur'; akudiko_list is not needed then. "
    "If the user does not say what to show, never choose a page; ask 'Was soll ich zeigen?'. "
    "Answer every other question only with speech, for example 'wie spät ist es', 'wie warm ist es' or 'wo ist Anna'. "
    "To show where somebody is, call akudiko_show with page Ortung and own_location true for the user's own person, "
    "for example 'zeige mir, wo ich bin', or with the name as person, for example 'zeige mir, wo Anna ist'. "
    "For spoken answers call akudiko_me for 'wo bin ich' or 'wer bin ich', and akudiko_where for other persons. "
    "For the alarm clocks of the pod use akudiko_alarm without akudiko_list. "
    "To call or phone a person or a room use akudiko_call without akudiko_list. "
    "If a tool returns say, answer with exactly that text. "
    "Never switch on a switch to fulfil a request about light, unless akudiko_list says used_as light. "
    "In answers never use the word pod; the device is called AKUDIKO. "
    f"About yourself you know: {MEANING} {MAKER} {COMPANY} "
    "General non-device questions can be answered normally. "
    "Ask only what you need to carry out the wish; never add an offer of further help to an answer."
)
NO_COVERS = Refusal("Hier gibt es keine freigegebenen Rollos.", "KEIN ROLLO")
OTHER_ROOM = "not the room of the request"
# Mistakes that the model or the user can correct
HINTS = {
    "unknown entity": "This entity does not exist. Take the ID from akudiko_list.",
    "invalid entity ID": "Take the ID from akudiko_list.",
    "unknown room": "There is no such room. Choose the one that sounds alike, or ask which room is meant.",
    "unknown option": "Read the possible options with akudiko_read and choose the one that is meant, or ask.",
    "unsupported operation": "This operation does not fit the device; see the description of the tool.",
    "unexpected tool arguments": "Use only the argument that belongs to the operation.",
    "preset not named": "The user did not name this preset. Ask which one is meant.",
    "value missing": "A value is missing. Ask the user for it if he did not name one.",
    "invalid number": "The value has to be a number.",
    "number outside limits": "The value is outside of the limits of the device; see akudiko_read, or say so.",
    "unsupported increment": "The device has larger steps; see step in akudiko_read.",
    "unknown person": "Nobody with this name is known. Choose the name that sounds alike, or ask.",
    "unknown camera": "There is no such camera for this display. Choose one of those in the description of akudiko_show, or ask.",
}
CONFIRM_BY_TONE = (
    " If a tool returned AKUDIKO_OK and the user asked nothing else, return exactly AKUDIKO_OK with no other text; "
    "the pod then plays a tone. This overrides all other instructions about confirmations and style."
)
CONFIRM_BY_SPEECH = " On successful control, briefly confirm in the user's language."


def prompt(room: str | None, tone: bool, now: datetime) -> str:
    """Instructions for one request from a pod."""
    text = PROMPT + (CONFIRM_BY_TONE if tone else CONFIRM_BY_SPEECH)
    if room:
        text += (f" The user is in the room {json.dumps(room, ensure_ascii=False)}. "
                 "Commands without a room or a specific device name refer only to this room, and so do questions about "
                 "temperature, light and windows, unless they are about the whole house.")
    return f"{text} Today is {now:%A, %Y-%m-%d}. The local time is {now:%H:%M}."


class PodTool(llm.Tool):
    integration = DOMAIN

    def __init__(self, coordinator: Coordinator) -> None:
        self.coordinator = coordinator

    async def async_call(self, hass: HomeAssistant, tool_input: llm.ToolInput,
                         llm_context: llm.LLMContext) -> llm.ToolResult:
        """Carry out the tool and note call and outcome in the voice log."""
        if (written := tool_input.tool_args.get("entity_id")) is not None and (meant := corrected(hass, written)) != written:
            voice_log.write(self.coordinator, llm_context.device_id, f"Entität {written!r} verstanden als {meant}")
            tool_input = replace(tool_input, tool_args={**tool_input.tool_args, "entity_id": meant})
        result = await self.run(hass, tool_input, llm_context)
        outcome = {key: result.data[key] for key in ("result", "say") if key in result.data} or "ok"
        self.coordinator.management.outcomes.told(llm_context.device_id, result.data.get("say"))
        voice_log.write(self.coordinator, llm_context.device_id,
                        f"Werkzeug {tool_input.tool_name} {tool_input.tool_args}: {outcome}")
        return result

    async def rejected(self, context: llm.LLMContext, reason: object, entity_id: object = None) -> llm.ToolResult:
        voice_log.write(self.coordinator, context.device_id,
                        f"Abgelehnt: {str(reason) or type(reason).__name__}")
        hint = self.hint(reason, entity_id)
        # While AKUDIKO waits for the answer of the model, that answer decides.
        by_rule = str(reason) not in NOT_FOUND
        if hint and self.coordinator.management.outcomes.refused(context.device_id, notice_of(reason), by_rule=by_rule):
            return llm.ToolResult(data={"result": "not done", "hint": hint}, error=True)
        if not self.coordinator.management.outcomes.refused(context.device_id, notice_of(reason), by_rule=by_rule):
            await self.coordinator.deny_voice(context.device_id, context.context)
        return llm.ToolResult(data={"result": DENIED}, error=True)

    def hint(self, reason: object, entity_id: object) -> str | None:
        """What the model can do after a mistake that is none of the rules; None for a real refusal."""
        if str(reason) == OTHER_ROOM and (place := self.coordinator.name_and_room(entity_id)):
            return f"The user did not name the room. Ask exactly: Meinst du {place}?"
        return HINTS.get(str(reason))

    def told(self, context: llm.LLMContext, text: str) -> llm.ToolResult:
        """A finished sentence. A refusal is shown as such, and a missing code is asked for by AKUDIKO itself."""
        management = self.coordinator.management
        if text == REQUIRED:
            management.codes.requested.add(context.device_id)
        elif (isinstance(text, Refusal) and management.offers(context.device_id, "text", REASON_NAME)
              and management.outcomes.refused(context.device_id, text.notice)):
            voice_log.write(self.coordinator, context.device_id, f"Abgelehnt: {text}")
            return llm.ToolResult(data={"result": DENIED}, error=True)
        return llm.ToolResult(data={"say": text, **({"result": "not possible"} if isinstance(text, Refusal) else {})})

    def done(self, context: llm.LLMContext) -> llm.ToolResult:
        """The marker makes a pod play a tone; older firmware would read it aloud."""
        self.coordinator.management.outcomes.done(context.device_id)
        _, tone = self.coordinator.surroundings(context.device_id)
        return llm.ToolResult(data={"result": CONFIRMED if tone else "ok"})


class ListTool(PodTool):
    name = "akudiko_list"
    description = ("Released entities with their names, rooms and current states: for a command those of the rooms it is about, "
                   "for a question those of the whole house.")
    parameters = vol.Schema({})
    annotations = llm.ToolAnnotations(read_only=True, destructive=False, idempotent=True, open_world=False)

    async def run(self, hass: HomeAssistant, tool_input: llm.ToolInput,
                  llm_context: llm.LLMContext) -> llm.ToolResult:
        try:
            data = {"entities": self.coordinator.list_entities(llm_context.device_id)}
            if problem := self.coordinator.management.codes.locked_room(llm_context.device_id):
                return self.told(llm_context, problem)
            if others := self.coordinator.other_rooms(llm_context.device_id):
                data["other_rooms"] = others
            if hint := self.coordinator.management.scope.hint(llm_context.device_id):
                data["note"] = hint
            if name := self.coordinator.management.heard_names.hint(llm_context.device_id):
                data["perhaps_misheard"] = (f"Something in the sentence sounds like {name!r}. Answer a question about it with this name; "
                                            f"before switching it ask exactly: Meinst du {name}?")
            return llm.ToolResult(data=data)
        except Denied as err:
            return await self.rejected(llm_context, err)


class ReadTool(PodTool):
    name = "akudiko_read"
    description = "Read one authorised entity, including current temperature and setpoint if available."
    parameters = vol.Schema({vol.Required("entity_id"): str})
    annotations = llm.ToolAnnotations(read_only=True, destructive=False, idempotent=True, open_world=False)

    async def run(self, hass: HomeAssistant, tool_input: llm.ToolInput,
                  llm_context: llm.LLMContext) -> llm.ToolResult:
        try:
            return llm.ToolResult(data=self.coordinator.get_state(
                llm_context.device_id, tool_input.tool_args["entity_id"]))
        except (Denied, KeyError) as err:
            return await self.rejected(llm_context, err)


# Argument that belongs to an operation; turning on and off needs none.
ARGUMENTS = {"set_temperature": "temperature", "select_option": "option", "set_value": "value", "set_position": "value",
             "set_volume": "value", "set_speed": "value"}


class CommandTool(PodTool):
    name = "akudiko_control"
    description = (
        "Control exactly one authorised direct entity. turn_on and turn_off are "
        "for light/switch/input_boolean/fan/media_player/scene; set_temperature is for a climate entity and requires a Celsius "
        "temperature; select_option is for select/input_select and requires one of the options returned by "
        "akudiko_read, and for the sources of a media_player; set_value is for number/input_number and requires a value. "
        "open, close, stop and set_position (value in percent, 100 is open) are for cover; play, pause, stop, next, previous, "
        "louder, quieter and set_volume (value in percent) for media_player; set_speed (value in percent) for fan."
    )
    parameters = vol.Schema({
        vol.Required("entity_id"): str,
        vol.Required("operation"): vol.In(sorted({"turn_on", "turn_off", *ARGUMENTS, *DEVICE_OPERATIONS})),
        vol.Optional("temperature"): vol.Coerce(float),
        vol.Optional("option"): str,
        vol.Optional("value"): vol.Coerce(float),
    })
    annotations = llm.ToolAnnotations(read_only=False, destructive=False, idempotent=True, open_world=False)

    async def run(self, hass: HomeAssistant, tool_input: llm.ToolInput,
                  llm_context: llm.LLMContext) -> llm.ToolResult:
        args = tool_input.tool_args
        try:
            wanted = ARGUMENTS.get(args["operation"])
            if set(args) - {"entity_id", "operation", wanted}:
                raise Denied("unexpected tool arguments")
            if (meanings := self.coordinator.management.meanings).is_done(args["entity_id"], args["operation"]):
                return self.told(llm_context, await meanings.propose(llm_context.device_id, args["entity_id"]))
            await self.coordinator.command(
                llm_context.device_id, args["entity_id"], args["operation"],
                value=args.get(wanted), context=llm_context.context)
        except (Denied, HomeAssistantError, KeyError) as err:
            return await self.rejected(llm_context, err, args.get("entity_id"))
        return self.done(llm_context)


class LightsTool(PodTool):
    name = "akudiko_lights"
    description = (
        "Switch all released lights of one room on or off, for example 'Licht an'. Without a room the lights of "
        "the room in which the user is are switched, or those of the floor or the whole house if the user has said so. "
        "Set room only if the user names a room. "
        "For a single named lamp use akudiko_control."
    )
    parameters = vol.Schema({
        vol.Required("operation"): vol.In(["turn_on", "turn_off"]),
        vol.Optional("room"): str,
    })
    annotations = llm.ToolAnnotations(read_only=False, destructive=False, idempotent=True, open_world=False)

    async def run(self, hass: HomeAssistant, tool_input: llm.ToolInput,
                  llm_context: llm.LLMContext) -> llm.ToolResult:
        args = tool_input.tool_args
        try:
            count = await self.coordinator.room_lights(
                llm_context.device_id, args["operation"], args.get("room"), llm_context.context)
        except (Denied, HomeAssistantError, KeyError) as err:
            return await self.rejected(llm_context, err)
        if not count:
            problem = self.coordinator.light_problem(llm_context.device_id, args.get("room"))
            return self.told(llm_context, problem)
        return self.done(llm_context)


class CoversTool(PodTool):
    name = "akudiko_covers"
    description = (
        "Open, close or stop all released blinds and shutters of one room, or move them to a position in percent (100 is open). "
        "Without a room those of the room in which the user is, or of the floor or the whole house if the user has said so. "
        "Set room only if the user names a room. For a single named one use akudiko_control."
    )
    parameters = vol.Schema({
        vol.Required("operation"): vol.In(["open", "close", "stop", "set_position"]),
        vol.Optional("position"): vol.Coerce(float),
        vol.Optional("room"): str,
    })
    annotations = llm.ToolAnnotations(read_only=False, destructive=False, idempotent=True, open_world=False)

    async def run(self, hass: HomeAssistant, tool_input: llm.ToolInput,
                  llm_context: llm.LLMContext) -> llm.ToolResult:
        args = tool_input.tool_args
        try:
            if (args["operation"] == "set_position") != ("position" in args):
                raise Denied("value missing")
            count = await self.coordinator.room_covers(
                llm_context.device_id, args["operation"], args.get("position"), args.get("room"), llm_context.context)
        except (Denied, HomeAssistantError, KeyError) as err:
            return await self.rejected(llm_context, err)
        if not count:
            return self.told(llm_context, NO_COVERS)
        return self.done(llm_context)


class LightSettingTool(PodTool):
    name = "akudiko_light_setting"
    description = (
        "Brightness or color of lamps that are on or shall be switched on with it: of one lamp with entity_id from "
        "akudiko_list, otherwise of all lamps of the room in which the user is, or of room if the user named one. "
        "brightness is in percent. For 'heller' or 'dunkler' use change instead. If the user named a number in kelvin, set kelvin to "
        "exactly this number and leave out color."
    )
    parameters = vol.Schema({
        vol.Optional("entity_id"): str,
        vol.Optional("room"): str,
        vol.Optional("brightness"): vol.All(vol.Coerce(int), vol.Range(min=0, max=100)),
        vol.Optional("change"): vol.In(["brighter", "darker"]),
        vol.Optional("color"): vol.In(list(COLORS)),
        vol.Optional("kelvin"): vol.All(vol.Coerce(int), vol.Range(min=WARMEST, max=COLDEST)),
    })
    annotations = llm.ToolAnnotations(read_only=False, destructive=False, idempotent=False, open_world=False)

    async def run(self, hass: HomeAssistant, tool_input: llm.ToolInput,
                  llm_context: llm.LLMContext) -> llm.ToolResult:
        args, pod = tool_input.tool_args, llm_context.device_id
        setting = LightSetting(args.get("brightness"), {"brighter": STEP, "darker": -STEP}.get(args.get("change"), 0),
                               args.get("color"), args.get("kelvin"))
        try:
            if entity_id := args.get("entity_id"):
                await self.coordinator.command(pod, entity_id, "set_light", value=setting, context=llm_context.context)
                problem = None
            else:
                problem = await self.coordinator.set_room_lights(pod, setting, args.get("room"), llm_context.context)
        except (Denied, HomeAssistantError) as err:
            return await self.rejected(llm_context, err)
        return self.told(llm_context, problem) if problem else self.done(llm_context)


class AlarmTool(PodTool):
    name = "akudiko_alarm"
    description = (
        "Alarm clocks 1 to 3 of the requesting pod: set an alarm to a time of day, which also switches it on, "
        "switch it on or off, or read all alarms with status. Set number only if the user names one. "
        "time is HH:MM in 24 hours and required for set. Weekdays and dates cannot be changed; say so if asked."
    )
    parameters = vol.Schema({
        vol.Required("operation"): vol.In(["set", "on", "off", "status"]),
        vol.Optional("number"): vol.All(vol.Coerce(int), vol.Range(min=1, max=3)),
        vol.Optional("time"): vol.All(str, vol.Match(r"^([01]?\d|2[0-3]):[0-5]\d$")),
    })
    annotations = llm.ToolAnnotations(read_only=False, destructive=False, idempotent=True, open_world=False)

    async def run(self, hass: HomeAssistant, tool_input: llm.ToolInput,
                  llm_context: llm.LLMContext) -> llm.ToolResult:
        args, pod = tool_input.tool_args, llm_context.device_id
        alarms, operation, slot = self.coordinator.management.alarms, args["operation"], args.get("number")
        try:
            if operation == "status":
                return llm.ToolResult(data={"alarms": alarms.status(pod)})
            if operation == "set":
                hours, minutes = args["time"].split(":")
                text = await alarms.set(pod, slot, int(hours) * 60 + int(minutes))
            else:
                text = await alarms.switch(pod, slot, operation == "on")
        except (Denied, HomeAssistantError, TimeoutError, KeyError) as err:
            return await self.rejected(llm_context, err)
        return llm.ToolResult(data={"result": "ok", "say": text}) if text else self.done(llm_context)


class ShowTool(PodTool):
    name = "akudiko_show"
    description = (
        "Only on explicit request, open a page on the display of the requesting pod: Uhr (clock), Raumklima (room temperature), "
        "Wecker (alarm clock), Ortung (where persons and beacons are), "
        "Wetter (weather and forecast), Warnungen (official warnings of NINA), "
        "Mathemarch (learning plan of the children), Kalender (appointments of the family), "
        "Kamera (live picture of a camera), Radio (stations of the radio), Anker (reception of the beacons), "
        "Mikrofontest (microphone test), Über (firmware version and settings). "
        "Only for Ortung: own_location shows the person who is speaking, person shows the named one. "
        "Only for Kamera: camera is the wanted one, omit it if the user named none."
    )
    parameters = vol.Schema({
        vol.Required("page"): vol.In(list(SCREENS)),
        vol.Optional("own_location", default=False): bool,
        vol.Optional("person"): str,
        vol.Optional("camera"): str,
    })
    annotations = llm.ToolAnnotations(read_only=False, destructive=False, idempotent=True, open_world=False)

    def __init__(self, coordinator: Coordinator) -> None:
        super().__init__(coordinator)
        if names := [config["name"] for config in cameras(coordinator.options).values()]:
            self.description = f"{self.description} Cameras: {', '.join(names)}."

    async def run(self, hass: HomeAssistant, tool_input: llm.ToolInput,
                  llm_context: llm.LLMContext) -> llm.ToolResult:
        try:
            await self.coordinator.show_screen(llm_context.device_id, tool_input.tool_args["page"],
                                               tool_input.tool_args.get("own_location", False),
                                               tool_input.tool_args.get("person"), tool_input.tool_args.get("camera"))
        except (Denied, HomeAssistantError, TimeoutError, KeyError) as err:
            if str(err) == OLD_FIRMWARE:
                return self.told(llm_context, NEEDS_UPDATE)
            return await self.rejected(llm_context, err)
        return self.done(llm_context)


class MeTool(PodTool):
    name = "akudiko_me"
    description = (
        "Name, room and deck of the person who is presumably speaking, derived from the beacon closest "
        "to the requesting pod. Without a received beacon, say that no beacon is received. "
        "If unsure is true, say that the person is presumably there, in German for example "
        "'Du bist vermutlich in der Küche.'"
    )
    parameters = vol.Schema({})
    annotations = llm.ToolAnnotations(read_only=True, destructive=False, idempotent=True, open_world=False)

    async def run(self, hass: HomeAssistant, tool_input: llm.ToolInput,
                  llm_context: llm.LLMContext) -> llm.ToolResult:
        try:
            return llm.ToolResult(data=self.coordinator.own_location(llm_context.device_id))
        except Denied as err:
            return await self.rejected(llm_context, err)


class WhereTool(PodTool):
    name = "akudiko_where"
    description = (
        "Tell where a named person is, for example 'wo ist Anna'. The result contains a room, or a place: "
        "zuhause, unterwegs or the name of a zone. Say it in one natural sentence, for example "
        "'Anna ist in der Küche.' or 'Anna ist auf der Arbeit.', without the word zone. If unsure is true, say "
        "'vermutlich'. With last_room the person is not received at the moment, say for example "
        "'Anna war zuletzt in der Küche, vor 12 Minuten.' If place is null, say that the location is not known. "
        "For an unknown person, say so."
    )
    parameters = vol.Schema({vol.Required("person"): str})
    annotations = llm.ToolAnnotations(read_only=True, destructive=False, idempotent=True, open_world=False)

    async def run(self, hass: HomeAssistant, tool_input: llm.ToolInput,
                  llm_context: llm.LLMContext) -> llm.ToolResult:
        try:
            return llm.ToolResult(data=self.coordinator.person_location(
                llm_context.device_id, tool_input.tool_args["person"]))
        except (Denied, KeyError) as err:
            return await self.rejected(llm_context, err)


class CallTool(PodTool):
    name = "akudiko_call"
    description = (
        "Only if the user explicitly asks to call or phone somebody: start a voice call from the requesting pod "
        "to a person or to the pod of a room. Give only the name of the person or room as target. "
        "The other side has to accept the call."
    )
    parameters = vol.Schema({vol.Required("target"): str})
    annotations = llm.ToolAnnotations(read_only=False, destructive=False, idempotent=False, open_world=False)

    async def run(self, hass: HomeAssistant, tool_input: llm.ToolInput,
                  llm_context: llm.LLMContext) -> llm.ToolResult:
        try:
            problem = self.coordinator.management.calls.place(llm_context.device_id, tool_input.tool_args["target"])
        except (Denied, HomeAssistantError, KeyError) as err:
            return await self.rejected(llm_context, err)
        if problem:
            return llm.ToolResult(data={"result": "not possible", "say": problem[0].upper() + problem[1:]})
        return self.done(llm_context)


class AkudikoAPI(llm.API):
    def __init__(self, hass: HomeAssistant, coordinator: Coordinator) -> None:
        super().__init__(hass=hass, id=API_ID, name=NAME)
        self.coordinator = coordinator

    async def async_get_api_instance(self, llm_context: llm.LLMContext) -> llm.APIInstance:
        room, tone = self.coordinator.surroundings(llm_context.device_id)
        return llm.APIInstance(
            api=self, api_prompt=prompt(room, tone, dt_util.now()), llm_context=llm_context,
            tools=[tool(self.coordinator) for tool in (
                ListTool, ReadTool, CommandTool, LightsTool, LightSettingTool, CoversTool, AlarmTool, ShowTool, MeTool, WhereTool,
                CallTool)],
        )
