"""Conversation agent of the pods: simple commands at once, the rest by a language model."""
from __future__ import annotations

from dataclasses import replace
import logging
from typing import Literal

from homeassistant.components import conversation
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import MATCH_ALL
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er, intent
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import voice_log
from .about_itself import about_itself, asks_for_version, installed_versions
from .calendar_sentences import calendar_question, entered
from .cover_sentences import cover_command
from .const import AGENT_OPTION, CONFIRMED, DENIED, DOMAIN, REASON_NAME, UNCLEAR, VERSION
from .coordinator import OLD_FIRMWARE
from .dodena.sentences import confirmed, declined
from .dodena.values import without_keys
from .firmware import Firmware
from .held_answer import HeldAnswer
from .light_sentences import light_setting, wrong_light
from .light_settings import STEP, LightSetting
from .message_sentences import MessageOrder, message_order
from .named_lamps import lamp_command
from .outcome import ASKED_AGAIN, without_internals
from .own_volume import volume_command
from .places import plain
from .policy import Denied
from .recent_actions import recent_question
from .refusal import NEEDS_UPDATE, NO_DATA, NOT_UNDERSTOOD, NOT_UNDERSTOOD_NOTICE, Refusal, notice_of
from .reminder_sentences import Order
from .room_temperature import temperature_question
from .sentences import (LIGHT_TOPIC, alarm_command, alert_command, call_command, first_sentence, is_question, light_command,
                        nearly_red_alert, only_called, only_question, page_command, ringing_command, shows_nothing, well_heard)
from .spoken_times import spoken_times
from .talk import only_polite
from .thermostat import known_preset
from .time_of_day import asks_for_time, told_time
from .thermostat_sentences import room_names, thermostat_command, warmth_command
from .voice_code import REQUIRED

_LOGGER = logging.getLogger(__name__)
UNIQUE_ID = "conversation"
HIDDEN = "(persönliche Werte, nicht gespeichert)"
SHOW_WHAT = "Was soll ich zeigen?"
LISTENING = "Ja?"
NOT_FOUND_AGAIN = "Das finde ich nicht. Nenne bitte den Raum oder das Gerät."
LOOK_AGAIN = "Sieh jetzt mit akudiko_list nach und beantworte dann diese Frage: {}"


def own_agent(hass: HomeAssistant) -> str | None:
    return er.async_get(hass).async_get_entity_id("conversation", DOMAIN, UNIQUE_ID)


def selectable(hass: HomeAssistant, entity_id: str) -> bool:
    """A language model; the built-in agent would bypass the rules for rooms."""
    return (entity_id.startswith("conversation.") and hass.states.get(entity_id) is not None
            and entity_id not in {own_agent(hass), conversation.HOME_ASSISTANT_AGENT})


def replace_question(chat_log: conversation.ChatLog, text: str) -> None:
    """Take the last words of the user out of the talk, which the language model may read later."""
    for number, content in reversed(list(enumerate(chat_log.content))):
        if content.role == "user":
            chat_log.content[number] = replace(content, content=text)
            return


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    async_add_entities([AkudikoAgent(entry.runtime_data)])


class AkudikoAgent(conversation.ConversationEntity):
    _attr_name = "AKUDIKO"
    _attr_unique_id = UNIQUE_ID

    def __init__(self, coordinator) -> None:
        self.coordinator = coordinator

    @property
    def supported_languages(self) -> list[str] | Literal["*"]:
        return MATCH_ALL

    @property
    def model(self) -> str | None:
        """Language model selected in the options."""
        agent = self.coordinator.options.get(AGENT_OPTION)
        return agent if agent and selectable(self.hass, agent) else None

    @property
    def supports_streaming(self) -> bool:
        agent = conversation.async_get_agent(self.hass, self.model) if self.model else None
        return bool(getattr(agent, "supports_streaming", False))

    async def _async_handle_message(self, user_input: conversation.ConversationInput,
                                    chat_log: conversation.ChatLog) -> conversation.ConversationResult:
        pod, management = user_input.device_id, self.coordinator.management
        if self.registered(pod):
            management.talk.begin(pod)
        if code := management.codes.heard(pod, user_input.text):
            # Neither the model nor any log may ever get the code.
            voice_log.write(self.coordinator, pod, "Erkannt: (Autorisierungscode)")
            answer, question = await management.codes.redeem(pod, code) if self.registered(pod) else (DENIED, None)
            replace_question(chat_log, question or "(Autorisierung)")
            if question is None:
                return await self.say(user_input, chat_log, answer)
            user_input = replace(user_input, text=question)
        voice_log.write(self.coordinator, pod, f"Erkannt: {user_input.text!r}")
        if self.registered(pod):
            if (text := only_question(well_heard(user_input.text))) != user_input.text:
                voice_log.write(self.coordinator, pod, f"Verstanden als: {text!r}")
                replace_question(chat_log, text)
                user_input = replace(user_input, text=text)
            management.recent.begin(pod, user_input.text)
        management.private_talk.begin(pod)
        management.codes.begin(pod)
        answer = await self.own_answer(user_input)
        if answer is None and (first := first_sentence(user_input.text)):
            # A command, and then somebody in the room has gone on talking.
            answer = await self.own_answer(replace(user_input, text=first))
        if answer is None:
            if self.model:
                with HeldAnswer(chat_log, management.output.player(pod) is not None) as held:
                    result = await self.model_answer(user_input)
                    held.release(result.response.speech.get("plain", {}).get("speech"))
                return result
            answer = "In AKUDIKO ist kein Sprachmodell ausgewählt."
        if self.registered(pod):
            management.scope.note(pod, user_input.text, answer)
        return await self.say(user_input, chat_log, answer)

    def registered(self, pod: str | None) -> bool:
        return pod in self.coordinator.options.get("pods", {})

    async def say(self, user_input: conversation.ConversationInput, chat_log: conversation.ChatLog,
                  answer: str) -> conversation.ConversationResult:
        """Answer of AKUDIKO itself."""
        pod, management = user_input.device_id, self.coordinator.management
        if answer == REQUIRED:
            management.codes.keep(pod, user_input.text)
        notice = answer.notice if isinstance(answer, Refusal) else ""
        if isinstance(answer, Refusal) and await self.show_reason(pod, notice):
            answer = DENIED
        # The markers for the pod do not belong into the history of the language model.
        note = {CONFIRMED: "Erledigt.", DENIED: "Abgelehnt."}.get(answer, answer)
        if private := management.private_talk.end(pod):
            note = HIDDEN
        management.recent.end(pod, not private and answer != REQUIRED)
        voice_log.write(self.coordinator, pod,
                        f"Antwort von AKUDIKO ohne Sprachmodell: {note!r}{f' ({notice})' if notice else ''}")
        chat_log.async_add_assistant_content_without_tools(
            conversation.AssistantContent(agent_id=user_input.agent_id, content=note))
        response, expects = intent.IntentResponse(language=user_input.language), self.expects_answer(pod, answer)
        response.async_set_speech(await management.output.instead(pod, spoken_times(answer), expects))
        return conversation.ConversationResult(response=response, conversation_id=chat_log.conversation_id,
                                               continue_conversation=expects)

    async def model_answer(self, user_input: conversation.ConversationInput) -> conversation.ConversationResult:
        """Answer of the language model, corrected by what really happened."""
        pod, management = user_input.device_id, self.coordinator.management
        registered, speech, notice, looked_again = self.registered(pod), None, "", False
        about_light = LIGHT_TOPIC.search(user_input.text.casefold())
        if about_light:
            self.coordinator.light_requests.add(pod)
        if registered:
            management.scope.begin(pod, user_input.text, confirmed(user_input.text))
            management.calendar.heard(pod, user_input.text)
            management.outcomes.begin(pod)
        try:
            result = await self.ask_model(user_input)
            speech = result.response.speech.get("plain", {}).get("speech")
            if (pod not in management.codes.requested and management.outcomes.unknown(pod, speech)
                    and is_question(user_input.text) and management.scope.overlooked(pod)):
                # It has looked in the wrong place. Nothing is unknown before the released entities were seen.
                voice_log.write(self.coordinator, pod, "Das Sprachmodell soll in den freigegebenen Entitäten nachsehen")
                looked_again = True
                result = await self.ask_model(replace(user_input, text=LOOK_AGAIN.format(user_input.text)))
                speech = result.response.speech.get("plain", {}).get("speech")
        finally:
            management.scope.end(pod, speech)
            if only_polite(user_input.text):
                management.outcomes.done(pod)
            answer, notice = management.outcomes.end(pod, speech, is_question(user_input.text))
            if about_light:
                self.coordinator.light_requests.discard(pod)
        if registered:
            if answer == UNCLEAR and looked_again:
                # It had understood the question; only the data are missing.
                answer = NO_DATA
            if pod in management.codes.requested:
                answer = REQUIRED
                management.codes.keep(pod, user_input.text)
            elif asked := management.calendar.asked(pod) or management.dodena.inventory.asked(pod) or management.meanings.asked(pod):
                # Asked in these words, whatever the model made of them: only then a yes has a clear meaning.
                answer, notice = asked, ""
            elif answer in (NO_DATA, UNCLEAR) and (reason := management.named_sensors.problem(pod, user_input.text)):
                answer, notice = reason, ""
            elif answer:
                answer = without_internals(without_keys(answer), user_input.text)
                if management.talk.answering(pod) and confirmed(user_input.text) and ASKED_AGAIN.match(answer):
                    # The yes has led nowhere, and the next one would not either.
                    answer = NOT_FOUND_AGAIN
            if answer == UNCLEAR:
                notice = NOT_UNDERSTOOD_NOTICE
                answer = DENIED if await self.show_reason(pod, notice) else NOT_UNDERSTOOD
            elif notice:
                await self.show_reason(pod, notice)
            if answer and answer != UNCLEAR:
                answer = spoken_times(answer)
            if answer != speech:
                speech = answer
                result.response.async_set_speech(speech)
            result.continue_conversation = self.expects_answer(pod, speech)
        elif answer == UNCLEAR:
            speech = NOT_UNDERSTOOD
            result.response.async_set_speech(speech)
        self.check_question(pod, speech)
        private = management.private_talk.remember(
            pod, user_input.conversation_id, result.conversation_id, management.private_talk.end(pod))
        management.recent.end(pod, not private and speech != REQUIRED)
        voice_log.write(self.coordinator, pod, f"Antwort des Sprachmodells: {HIDDEN if private else repr(speech)}"
                                               f"{f' ({notice})' if notice else ''}")
        if (spoken := await management.output.instead(pod, speech, result.continue_conversation)) != speech:
            result.response.async_set_speech(spoken)
        return result

    def expects_answer(self, pod: str | None, speech: str | None) -> bool:
        """The device listens again only after a question of AKUDIKO, and during a battle."""
        if not self.registered(pod):
            return (speech or "").rstrip().endswith("?")
        management = self.coordinator.management
        return management.talk.goes_on(pod, speech, required=management.battles.running(pod) or speech == REQUIRED or any(
            question.pending(pod) and question.question in (speech or "") for question in self.confirmations()))

    async def show_reason(self, pod: str | None, notice: str) -> bool:
        """Send the reason of a refusal to the display. False if the firmware cannot show one."""
        management = self.coordinator.management
        if not self.registered(pod) or not management.offers(pod, "text", REASON_NAME):
            return False
        try:
            await management.set_pod_entity(pod, "text", REASON_NAME, "set_value", value=notice)
        except (Denied, HomeAssistantError, TimeoutError):
            _LOGGER.debug("The reason of a refusal could not be shown")
        return True

    async def own_answer(self, user_input: conversation.ConversationInput) -> str | None:
        """Answer for the pod, or None if the language model has to decide."""
        pod = user_input.device_id
        if pod not in self.coordinator.options.get("pods", {}):
            return None
        try:
            if only_called(user_input.text):
                return LISTENING
            if (reply := await self.confirm_question(pod, user_input.text)) is not None:
                return reply
            alarms = self.coordinator.management.alarms
            if (command := ringing_command(user_input.text)) and alarms.ringing(pod):
                await alarms.answer(pod, command == "snooze")
                return self.done(pod)
            if (start := alert_command(user_input.text)) is not None:
                return await self.coordinator.management.crew.red_alert(pod, start) or self.done(pod)
            if (reply := await self.coordinator.management.quiet_time.answer(pod, user_input.text)) is not None:
                return reply
            if (reply := await self.coordinator.management.battles.answer(pod, user_input.text)) is not None:
                return reply
            if order := message_order(user_input.text, self.coordinator.management.messages.recipient):
                return await self.pass_on(pod, order)
            if (reply := await self.coordinator.management.doorbell.answer(pod, user_input.text)) is not None:
                return reply
            if (reply := about_itself(user_input.text)) is not None:
                return reply
            if asks_for_time(user_input.text):
                return told_time(dt_util.now())
            if asks_for_version(user_input.text):
                return await self.tell_version(pod)
            if (reply := await self.coordinator.management.briefing.answer(pod, user_input.text)) is not None:
                return reply
            if (reply := await self.coordinator.management.school.answer(pod, user_input.text)) is not None:
                return reply
            if asked := recent_question(user_input.text):
                return self.coordinator.management.recent.answer(pod, asked)
            if (reply := await self.coordinator.management.transit.answer(pod, user_input.text)) is not None:
                return reply
            if (reply := await self.coordinator.management.nina.speech.answer(pod, user_input.text)) is not None:
                return reply
            if shows_nothing(user_input.text):
                return SHOW_WHAT
            if page := page_command(user_input.text):
                return await self.show_page(pod, page)
            if (reply := self.coordinator.management.reachability.answer(pod, user_input.text)) is not None:
                return reply
            # Several rooms at once, or the room of the sentence before
            areas, text = self.reach(pod, user_input.text)
            if command := light_command(text):
                # "Nachtlicht" names no room, but perhaps a lamp.
                return (await self.switch_lights(pod, *command, user_input.context, areas)
                        or await self.switch_lamp(pod, text, user_input.context, areas))
            if (reply := await self.switch_lamp(pod, text, user_input.context, areas)) is not None:
                return reply
            if command := light_setting(text):
                return await self.set_lights(pod, *command, user_input.context, areas)
            if wrong := wrong_light(text):
                return await self.correct_light(pod, wrong, user_input.context, areas)
            if (command := cover_command(text)) and (
                    reply := await self.move_covers(pod, *command, user_input.context, areas)) is not None:
                return reply
            if (reply := await self.coordinator.management.radio.answer(pod, user_input.text)) is not None:
                return self.done(pod) if reply == CONFIRMED else reply
            if command := volume_command(user_input.text):
                return await self.set_volume(pod, *command, user_input.context)
            if (command := warmth_command(user_input.text)) and (
                    reply := await self.change_warmth(pod, *command, user_input.context)) is not None:
                return reply
            if (command := thermostat_command(user_input.text)) and (
                    reply := await self.set_thermostat(pod, *command, user_input.context)) is not None:
                return reply
            if (asked := temperature_question(user_input.text)) and (asked[0] is None or self.is_room(asked[0])) and (
                    reply := self.coordinator.management.room_temperature.answer(pod, asked[0])) is not None:
                return reply
            if order := self.coordinator.management.personal_reminders.order(pod, user_input.text, dt_util.now()):
                return await self.remind(pod, order)
            if command := alarm_command(user_input.text):
                return await self.set_alarm(pod, *command)
            if name := call_command(user_input.text):
                # "Kannst du Lukas anrufen" names nobody; the model understands it.
                if self.model is None or self.coordinator.management.calls.known(name):
                    return self.call(pod, name)
            if (reply := await self.coordinator.management.meanings.answer(pod, user_input.text)) is not None:
                return reply
            if (reply := await self.coordinator.management.openings.answer(pod, user_input.text)) is not None:
                return reply
            if (reply := self.coordinator.management.car.answer(pod, user_input.text)) is not None:
                return reply
            if (reply := self.coordinator.management.named_helpers.answer(pod, user_input.text)) is not None:
                return reply
            if (reply := await self.coordinator.management.dodena.answer(pod, user_input.text)) is not None:
                return self.done(pod) if reply == CONFIRMED else reply
            if (reply := await self.coordinator.management.energy.answer(pod, user_input.text)) is not None:
                return reply
            if (reply := self.coordinator.management.named_sensors.answer(pod, user_input.text)) is not None:
                return reply
            # Before the calendar, which would look for an appointment "Bus".
            if (reply := self.coordinator.management.transit.incomplete(pod, user_input.text)) is not None:
                return reply
            if question := calendar_question(user_input.text, dt_util.now().date()):
                return await self.coordinator.management.calendar.answer(pod, question)
            if (reply := self.coordinator.management.heard_names.answer(pod, user_input.text)) is not None:
                return reply
            if self.coordinator.management.talk.ended(pod, user_input.text):
                return self.done(pod)
            if nearly_red_alert(user_input.text):
                return self.coordinator.management.alert_question.ask(pod)
        except (Denied, HomeAssistantError, TimeoutError) as err:
            _LOGGER.warning("Command of an AKUDIKO could not be carried out: %s", err or type(err).__name__)
            if await self.show_reason(pod, notice_of(err)):
                return DENIED
            await self.coordinator.deny_voice(pod, user_input.context)
            return DENIED
        return None

    def confirmations(self) -> tuple:
        """Everything that is carried out only after a spoken yes."""
        management = self.coordinator.management
        return management.dodena.inventory, management.calendar, management.alert_question, management.meanings, management.heard_names

    async def confirm_question(self, pod: str, text: str) -> str | None:
        """Yes carries out what was asked last. Every other sentence cancels it and is answered as usual."""
        waiting = [question for question in self.confirmations() if question.pending(pod)]
        if not waiting:
            return None
        agreed = confirmed(text) or waiting[0] is self.coordinator.management.calendar and entered(text)
        if not agreed or len(waiting) > 1:
            for question in waiting:
                question.discard(pod)
            return waiting[0].declined if declined(text) else None
        reply = await waiting[0].confirm(pod)
        return self.done(pod) if reply == CONFIRMED else reply

    def check_question(self, pod: str, speech: str | None) -> None:
        """A yes counts only for the question that was really asked."""
        for question in self.confirmations():
            if question.pending(pod) and question.question not in (speech or ""):
                question.discard(pod)

    def reach(self, pod: str, text: str) -> tuple[set[str], str]:
        """Rooms of a sentence that names a floor, the whole house or nothing at all, and the rest of it."""
        scope = self.coordinator.management.scope
        try:
            # "oben" in "Bad oben" belongs to the name of the room.
            sentence = plain(text)
            if scope.places.wide(pod, scope.without_rooms(sentence)[1]) and (wide := scope.places.wide(pod, sentence)):
                return wide
        except Denied:
            return set(), text
        # "Und jetzt wieder aus" belongs to the room of the sentence before.
        return scope.rooms_before(pod, text), text

    async def switch_lights(self, pod: str, operation: str, names: list[str], context, areas: set[str]) -> str | None:
        room = next((name for name in names if self.is_room(name)), None)
        if names and room is None:
            return None
        if problem := self.coordinator.pod_problem(pod):
            return problem
        if await self.coordinator.room_lights(pod, operation, room, context, areas):
            return self.done(pod)
        return self.coordinator.light_problem(pod, room, areas)

    async def switch_lamp(self, pod: str, text: str, context, areas: set[str]) -> str | None:
        """One lamp by its name; None if none is clearly meant."""
        if (command := lamp_command(text)) is None:
            return None
        operation, spoken = command
        if (lamp := self.coordinator.management.named_lamps.meant(pod, spoken, areas)) is None:
            return None
        await self.coordinator.command(pod, lamp, operation, context=context)
        return self.done(pod)

    async def set_lights(self, pod: str, setting, names: list[str], context, areas: set[str]) -> str | None:
        """Brightness or color; None if the language model has to find out which room is meant."""
        room = next((name for name in names if self.is_room(name)), None)
        if names and room is None:
            return None
        if problem := self.coordinator.pod_problem(pod):
            return problem
        return await self.coordinator.set_room_lights(pod, setting, room, context, areas) or self.done(pod)

    async def correct_light(self, pod: str, wrong: str, context, areas: set[str]) -> str:
        """ "Zu dunkel" makes the light brighter, or switches it on."""
        if problem := self.coordinator.pod_problem(pod):
            return problem
        setting = LightSetting(change=STEP if wrong == "dunkel" else -STEP)
        reply = await self.coordinator.set_room_lights(pod, setting, None, context, areas)
        if reply and wrong == "dunkel":
            return await self.switch_lights(pod, "turn_on", [], context, areas)
        return reply or self.done(pod)

    async def move_covers(self, pod: str, operation: str, position: int | None, room: str | None, context,
                          areas: set[str]) -> str | None:
        """None if the language model has to find out which room or cover is meant."""
        if room is not None and not self.is_room(room):
            return None
        if problem := self.coordinator.pod_problem(pod):
            return problem
        return self.done(pod) if await self.coordinator.room_covers(pod, operation, position, room, context, areas) else None

    async def set_volume(self, pod: str, direction: int, percent: float | None, context) -> str:
        """Louder is about the music if some is playing here, otherwise about the voice of AKUDIKO."""
        volume = self.coordinator.management.own_volume
        if percent is None and (player := volume.player(pod)):
            await self.coordinator.command(pod, player, "louder" if direction > 0 else "quieter", context=context)
            return self.done(pod)
        reply = await volume.change(pod, direction, percent)
        return self.done(pod) if reply == CONFIRMED else reply

    async def change_warmth(self, pod: str, degrees: float, room: str | None, context) -> str | None:
        """None if the language model has to find out what is meant, for example with a heating that is off."""
        if room is not None:
            room = next((name for name in room_names(room) if self.is_room(name)), None)
            if room is None:
                return None
        return await self.coordinator.management.thermostats.change(pod, degrees, room, context)

    async def set_thermostat(self, pod: str, operation: str, value: object, room: str | None, context) -> str | None:
        """None if the language model has to find out which room or setting is meant."""
        if room is not None:
            room = next((name for name in room_names(room) if self.is_room(name)), None)
            if room is None:
                return None
        if (operation == "set_preset_mode" or operation == "turn_on" and value) and not known_preset(str(value)):
            return None
        thermostats = self.coordinator.management.thermostats
        reply = (await thermostats.start(pod, str(value), room, context) if operation == "turn_on" and value else
                 await thermostats.control(pod, operation, value, room, context))
        return self.done(pod) if reply == CONFIRMED else reply

    async def remind(self, pod: str, order: Order) -> str:
        reminders = self.coordinator.management.personal_reminders
        if order.operation == "list":
            return await reminders.list(pod)
        if order.operation == "delete":
            return await reminders.delete(pod, order.about, order.everything)
        if order.operation == "timers":
            return await reminders.timers(pod)
        if order.operation == "stop timer":
            return await reminders.stop_timer(pod, order.everything)
        if order.operation == "timer":
            return await reminders.start_timer(pod, order.due)
        if order.operation == "ask":
            return order.question
        return await reminders.add(pod, order.about, order.due, name=order.person)

    async def pass_on(self, pod: str, order: MessageOrder) -> str | None:
        """Message to a person; the language model words it if the sentence only reports what shall be said."""
        if order.indirect and self.model:
            return None
        return await self.coordinator.management.messages.send(pod, order.person, order.text, order.reported)

    async def show_page(self, pod: str, page: str) -> str:
        """Open a page of the display that was named."""
        try:
            await self.coordinator.show_screen(pod, page)
        except Denied as err:
            if str(err) != OLD_FIRMWARE:
                raise
            return NEEDS_UPDATE
        return self.done(pod)

    async def tell_version(self, pod: str) -> str:
        """Say which versions are installed; the page with the version opens as well."""
        try:
            await self.coordinator.show_screen(pod, "Über")
        except (Denied, HomeAssistantError, TimeoutError):
            _LOGGER.debug("The page with the version could not be opened")
        return installed_versions(Firmware(self.coordinator.management, pod).version(), VERSION)

    async def set_alarm(self, pod: str, slot: int | None, operation: str, minute: int | None) -> str:
        alarms = self.coordinator.management.alarms
        text = await (alarms.set(pod, slot, minute) if operation == "set" else alarms.switch(pod, slot, operation == "on"))
        return text or self.done(pod)

    def call(self, pod: str, name: str) -> str:
        # Names are spoken in lower case after parsing.
        problem = self.coordinator.management.calls.place(pod, name)
        return problem[0].upper() + problem[1:] if problem else self.done(pod)

    def done(self, pod: str) -> str:
        _, tone = self.coordinator.surroundings(pod)
        return CONFIRMED if tone else "Erledigt."

    def is_room(self, name: str) -> bool:
        try:
            self.coordinator.area_by_name(name)
        except Denied:
            return False
        return True

    async def ask_model(self, user_input: conversation.ConversationInput) -> conversation.ConversationResult:
        talk = self.coordinator.management.private_talk.model_talk(user_input.device_id, user_input.conversation_id)
        return await conversation.async_converse(
            self.hass, user_input.text, talk, user_input.context,
            language=user_input.language, agent_id=self.model, device_id=user_input.device_id,
            satellite_id=user_input.satellite_id, extra_system_prompt=user_input.extra_system_prompt)
