"""How loud AKUDIKO itself speaks, changed by voice."""
from __future__ import annotations

import math
import re

from . import voice_log
from .const import CONFIRMED
from .policy import Denied
from .refusal import Refusal
from .number_words import value
from .sentences import words

SPEAKER_NAME = "Lautsprecher"
STEP = 0.1                        # 6 dB, see tone_level.h
QUIETEST, LOUDEST = 0.35, 1.0     # the same range as in the settings of the device
LOWEST_DB, HIGHEST_DB = -48, 12   # at 0 and 100 %, see tone_level.h
SELF = r"(?:es|das|(?:die |deine )?lautstärke(?: von (?:akudiko|dir))?|(?:die |deine )?(?:stimme|sprache|ansagen?)|dich)"
CHANGE = r"(?:(?:etwas|ein bisschen|ein wenig|viel|noch) )*(?P<change>lauter|leiser)"
SENTENCES = tuple(re.compile(pattern) for pattern in (
    rf"(?:mache?|stelle?|sprich|rede|sei)(?: {SELF})? {CHANGE}", rf"(?:{SELF} )?{CHANGE}(?: (?:sprechen|reden|stellen|machen))?",
    rf"(?:(?:mache?|stelle?|setze?) )?{SELF} auf (?P<percent>\d{{1,3}})(?: prozent)?(?: stellen)?",
    rf"(?:(?:mache?|stelle?|setze?) )?{SELF} auf (?P<level>(?:minus |plus |-)?\w+) (?:db|d b|dezibel)(?: stellen)?",
    r"(?:(?:du bist|das ist|es ist|ist) )?(?:viel )?zu (?P<wrong>laut|leise)"))


def percent_of(level: float) -> float:
    """Percent of the player for a level in decibels: 0 dB is 80 %."""
    return 100 * (level - LOWEST_DB) / (HIGHEST_DB - LOWEST_DB)


def decibels(percent: float) -> str:
    """For example "0 dB" or "−27 dB", as in the settings of the device."""
    level = round(LOWEST_DB + percent / 100 * (HIGHEST_DB - LOWEST_DB))
    return f"{'−' if level < 0 else ''}{abs(level)} dB"


def spoken_decibels(percent: float) -> str:
    return decibels(percent).replace("−", "minus ").replace("dB", "Dezibel")


def spoken_level(text: str) -> int | None:
    """ "minus 27", "-27" or "null" as a number."""
    sign, number = re.fullmatch(r"(minus |plus |-)?(\w+)", text).groups()
    digits = value(number)
    return None if digits is None else -int(digits) if sign in ("minus ", "-") else int(digits)


def volume_command(text: str) -> tuple[int, float | None] | None:
    """Direction, or a level in percent."""
    # words() keeps a hyphen only inside a word
    sentence = words(re.sub(r"(?<!\w)[-−–] ?(?=\d)", "minus ", text))
    for pattern in SENTENCES:
        if match := pattern.fullmatch(sentence):
            found = match.groupdict()
            if percent := found.get("percent"):
                return (0, int(percent)) if int(percent) <= 100 else None
            if level := found.get("level"):
                return None if (number := spoken_level(level)) is None else (0, percent_of(number))
            return 1 if "lauter" in (found.get("change"), "") or found.get("wrong") == "leise" else -1, None
    return None


class OwnVolume:
    def __init__(self, management):
        self.m = management
        self.c = management.c

    async def change(self, pod: str, direction: int, percent: float | None) -> str:
        """The confirmation, or a sentence if nothing can be changed."""
        if self.m.talk.answering(pod):
            # The microphone was open without a wake word: perhaps nobody meant the device.
            return Refusal("Meine Lautstärke ändere ich nur nach dem Aktivierungswort.", "ERST HEY AKUDIKO")
        from .coordinator import pod_entity
        self.c.verify_origin(pod)
        entity_id = pod_entity(self.c.hass, pod, "media_player", SPEAKER_NAME)
        state = self.c.hass.states.get(entity_id) if entity_id else None
        level = state.attributes.get("volume_level") if state else None
        if not isinstance(level, (int, float)):
            raise Denied("unavailable")
        wanted = max(QUIETEST, min(LOUDEST, level + direction * STEP if percent is None else percent / 100))
        if percent is None and abs(wanted - level) < 0.01:
            return Refusal(f"{'Lauter' if direction > 0 else 'Leiser'} geht es nicht.", "GRENZE ERREICHT")
        await self.m.set_pod_entity(pod, "media_player", SPEAKER_NAME, "volume_set", volume_level=round(wanted, 2))
        voice_log.write(self.c, pod, f"Lautstärke auf {round(wanted * 100)} % gestellt ({decibels(wanted * 100)})")
        if percent is not None and not math.isclose(wanted, percent / 100, abs_tol=0.005):
            # What was asked for lies beyond the range.
            edge, way = ("leiseste", "Leiser") if wanted == QUIETEST else ("lauteste", "Lauter")
            return f"{way} geht es nicht. Das ist jetzt die {edge} Stufe, {spoken_decibels(wanted * 100)}."
        return CONFIRMED

    def player(self, pod: str) -> str | None:
        """Released player that plays in the room of the device: "lauter" is then about the music."""
        area = self.c.verify_origin(pod)
        playing = [entity_id for entity_id in self.c.entities_of("media_player", area)
                   if self.c.hass.states.get(entity_id).state == "playing" and self.c.permitted(pod, entity_id)]
        return playing[0] if len(playing) == 1 else None
