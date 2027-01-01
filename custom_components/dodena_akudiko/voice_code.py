"""Spoken authorization: first name, three words of the spelling alphabet and three digits.

The code is an addition to the beacon, not a replacement: it counts only for the
person whose beacon is closest to the asked device. It never reaches the language
model, the voice log or the history of the talk.
"""
from __future__ import annotations

from collections import defaultdict
import hashlib
import hmac
import re
import secrets
import time

from . import voice_log
from .const import DENIED, PERSONS_OPTION
from .crew import NO_BEACON
from .refusal import Refusal
from .sentences import only_called, only_question, well_heard, words
from .talk import ends

REQUIRED = "Autorisierung erforderlich."
ACCEPTED = "Autorisierung akzeptiert."
NO_CODE = Refusal("Für dich ist in AKUDIKO noch kein Autorisierungscode festgelegt.", "KEIN CODE")
NO_PERSON = Refusal("Zu diesem Beacon ist in Home Assistant keine Person hinterlegt.", "KEINE PERSON")
FOREIGN = Refusal("Das ist ein fremdes Privatquartier.", "PRIVATQUARTIER")
VALID = 300.0             # seconds
QUESTION_KEPT = 60.0      # seconds in which the code answers the question before it
AGAIN = 30.0              # seconds after a wrong code in which the next sentence is one again
ATTEMPTS, LOCKED = 5, 120.0
# Reasons for the voice log. They never contain anything that was said, because it may be a part of the code.
OFTEN = "nach mehreren Fehlversuchen für kurze Zeit gesperrt"
NOBODY = "der nächste Beacon gehört zu keiner Person"
NOT_SET = "für die Person des nächsten Beacons ist kein Code festgelegt"
INCOMPLETE = "nicht vollständig verstanden, erwartet werden Vorname, drei Buchstabierwörter und zuletzt drei einzelne Ziffern"
OTHER_NAME = "der Vorname gehört nicht zur Person des nächsten Beacons"
WRONG = "Buchstabierwörter oder Ziffern stimmen nicht"
ALPHABET = {word: words[0] for words in (
    ("alpha", "alfa"), ("bravo",), ("charlie", "charly", "scharlie"), ("delta",), ("echo",), ("foxtrott", "foxtrot"),
    ("golf",), ("hotel",), ("india", "indien"), ("juliett", "juliet", "juliette"), ("kilo",), ("lima",),
    ("mike", "maik"), ("november",), ("oscar", "oskar"), ("papa",), ("quebec", "kebec"), ("romeo",), ("sierra",),
    ("tango",), ("uniform",), ("victor", "viktor"), ("whiskey", "whisky"), ("xray",), ("yankee",), ("zulu",),
) for word in words}
DIGITS = {word: str(number) for number, words in enumerate((
    ("null",), ("eins",), ("zwei", "zwo"), ("drei",), ("vier",), ("fünf",), ("sechs",), ("sieben",), ("acht",),
    ("neun",))) for word in words}
INTRODUCTION = {"computer", "akudiko", "bitte", "autorisierung", "autorisierungscode", "autorisiere", "code", "authorisierung"}


def single(word: str) -> str:
    """A word without double letters, which the speech recognition writes as it likes."""
    return re.sub(r"(\w)\1+", r"\1", word)


LONGEST = 50       # letters of words that were written together
PARTS = {single(word): meaning for word, meaning in (ALPHABET | DIGITS).items()}


def parts_of(word: str) -> list[list[str]]:
    """All ways to read a word as spelling words and digits that were written together."""
    if not word:
        return [[]]
    return [[meaning, *rest] for part, meaning in PARTS.items() if word.startswith(part) for rest in parts_of(word[len(part):])]


def separated(word: str) -> list[str]:
    """ "alphabravo" becomes two words, as long as there is only one way to read it."""
    joined = word not in ALPHABET and word not in DIGITS and len(word) <= LONGEST
    found = {tuple(parts) for parts in parts_of(single(word))} if joined else set()
    return list(next(iter(found))) if len(found) == 1 else [word]


def spoken_code(text: str) -> tuple[str, str] | None:
    """Name and code of a sentence. An empty code stands for something that only resembles one."""
    text = re.sub(r"\bx[ -]ray\b", "xray", text.casefold())
    apart, joined = ([token for word in re.findall(r"\w+", text) for token in
                      (list(word) if word.isdigit() else [DIGITS[word]] if word in DIGITS else read(word))]
                     for read in (separated, lambda word: [word]))
    # "Golfhotel um 8" must not become a code, so words are only taken apart if there are enough of them.
    letters = sum(token in ALPHABET for token in apart)
    enough = letters >= 3 or letters == 2 and all(token.isdigit() for token in apart[-3:])
    return resembled(apart if enough else joined)


def resembled(tokens: list[str]) -> tuple[str, str] | None:
    """Name and code of the words of a sentence, or None if they have nothing to do with one."""
    spelled = [i for i, token in enumerate(tokens) if token in ALPHABET]
    digits = [i for i, token in enumerate(tokens) if token.isdigit()]
    announced = any(token in INTRODUCTION - {"computer", "akudiko", "bitte"} for token in tokens)
    # "Golf mit Papa um 15 Uhr" is none: in a code the digits come last.
    pair = len(spelled) == 2 and spelled[1] - spelled[0] <= 2 and tokens[-1].isdigit()
    if not (len(spelled) >= 3 or pair or announced and (spelled or digits)):
        return None
    tail = tokens[-6:]
    name = " ".join(token for token in tokens[:-6] if token not in INTRODUCTION)
    if name and all(token in ALPHABET for token in tail[:3]) and all(token.isdigit() for token in tail[3:]):
        return name, code_of(tail)
    return name, ""


def code_of(tokens) -> str:
    return " ".join(ALPHABET.get(token, token) for token in tokens)


def typed_code(text: str) -> str | None:
    """Code entered in the options, without a name."""
    found = spoken_code(f"name {text}")
    return found[1] if found and found[0] == "name" and found[1] else None


def digest(code: str, salt: str) -> str:
    # Deliberately slow, because there are only some million codes.
    return hashlib.scrypt(code.encode(), salt=bytes.fromhex(salt), n=2 ** 14, r=8, p=1).hex()


def protect(code: str) -> dict:
    salt = secrets.token_hex(16)
    return {"salt": salt, "hash": digest(code, salt)}


class VoiceCodes:
    def __init__(self, management):
        self.m = management
        self.c = management.c
        self.clock = time.monotonic
        self.grants: dict[str, tuple[str, float]] = {}        # device -> person and end of the authorization
        self.questions: dict[str, tuple[str, float]] = {}     # device -> question that waits for the code
        self.requested: set[str] = set()                      # devices whose current answer needs a code
        self.expected: dict[str, float] = {}                  # device -> until when the next sentence is a code
        self.attempts = defaultdict(list)                     # device or person -> times of wrong codes

    def clear(self) -> None:
        self.grants.clear()
        self.questions.clear()
        self.expected.clear()
        self.requested.clear()

    @property
    def persons(self) -> dict[str, dict]:
        return self.c.options.get(PERSONS_OPTION, {})

    def person_at(self, pod: str) -> str | None:
        """Person whose beacon is closest to a device."""
        label = self.m.crew.closest(pod)
        return self.m.presence.person(label) if label else None

    def granted(self, pod: str) -> str | None:
        """Person who is authorized at a device and still there."""
        person, until = self.grants.get(pod, (None, 0.0))
        if person is None:
            return None
        if self.clock() >= until or self.m.crew.closest(pod) is None:
            del self.grants[pod]
            return None
        return person if self.person_at(pod) == person else None

    def update(self) -> None:
        """An authorization ends for good as soon as the beacon is gone, even if nobody asks meanwhile."""
        for pod in list(self.grants):
            self.granted(pod)

    def gate(self, pod: str) -> str | None:
        """None if somebody is authorized, otherwise what is missing."""
        if self.granted(pod):
            return None
        person = self.person_at(pod)
        if person is None:
            return NO_PERSON if self.m.crew.closest(pod) else NO_BEACON
        return REQUIRED if self.persons.get(person, {}).get("hash") else NO_CODE

    def own(self, person: str | None, key: str) -> list[str]:
        """Private quarters ("areas") or calendars of a person."""
        return self.persons.get(person, {}).get(key, []) if person else []

    def locked_room(self, pod: str) -> str | None:
        """Answer to a request that is only about private quarters elsewhere, or None."""
        found = self.m.scope.understood(pod)
        options = self.c.options
        if not found or not found[0] <= set(options.get("private_areas", [])) - {self.c.verify_origin(pod)}:
            return None
        if found[0] <= self.m.authorized_areas(pod) | self.m.own_areas(pod):
            return None
        return self.gate(pod) if found[0] <= set(self.own(self.person_at(pod), "areas")) else FOREIGN

    def begin(self, pod: str) -> None:
        self.requested.discard(pod)

    def keep(self, pod: str, question: str) -> None:
        """Remember what shall be answered after the code. Whatever is said next counts as the code."""
        self.questions[pod] = question, self.clock() + QUESTION_KEPT
        self.expected[pod] = self.clock() + QUESTION_KEPT

    def heard(self, pod: str | None, text: str) -> tuple[str, str] | None:
        """Name and code of a sentence. After "Autorisierung erforderlich" that is every sentence, also a
        misheard one, because a part of the code may be in it. Only "Abbrechen" and the like end the waiting,
        and the same question again is answered as before."""
        until = self.expected.pop(pod, 0.0)
        awaited = self.clock() < until
        if awaited and only_called(text):
            self.expected[pod] = until             # the code follows now
            return None
        if code := spoken_code(text):
            return code
        if awaited and self.repeated(pod, text):
            return None                            # asks for the code once more
        if awaited and ends(text):
            self.questions.pop(pod, None)
            return None
        return ("", "") if awaited else None

    def repeated(self, pod: str | None, text: str) -> bool:
        """Whether somebody only asks the same again. Word for word, because everything else may be a part of the code."""
        question, until = self.questions.get(pod, ("", 0.0))
        return bool(words(question)) and self.clock() < until and words(question) in (
            words(text), words(only_question(well_heard(text))))

    async def redeem(self, pod: str, spoken: tuple[str, str]) -> tuple[str, str | None]:
        """Answer to a spoken code, and the question that can be answered now."""
        name, code = spoken
        person, now = self.person_at(pod), self.clock()
        waiting = [self.attempts[key] for key in {pod, person} - {None}]
        for times in waiting:
            if times and now - times[-1] >= LOCKED:
                times.clear()
        state = self.c.hass.states.get(person) if person else None
        full = state.name.casefold().split() if state else []
        names = {" ".join(re.findall(r"\w+", " ".join(words))) for words in (full, full[:1]) if words}
        config = self.persons.get(person, {})
        # The calculation always runs, so that the duration tells nothing.
        known = config if config.get("hash") else {"salt": "00" * 16, "hash": ""}
        result = await self.c.hass.async_add_executor_job(digest, code or "-", known["salt"])
        right = hmac.compare_digest(result, known["hash"]) and bool(code) and name in names
        locked = any(len(times) >= ATTEMPTS for times in waiting)
        if locked or not right:
            reason = (OFTEN if locked else NOBODY if person is None else NOT_SET if not config.get("hash")
                      else INCOMPLETE if not code else OTHER_NAME if name not in names else WRONG)
            voice_log.write(self.c, pod, f"Autorisierungscode abgelehnt: {reason}")
            for times in [] if locked else waiting:
                times.append(now)
            if now < self.questions.get(pod, (None, 0.0))[1]:
                self.expected[pod] = now + AGAIN
            return DENIED, None
        for times in waiting:
            times.clear()
        self.grants[pod] = person, now + VALID
        question, until = self.questions.pop(pod, (None, 0.0))
        return ACCEPTED, question if now < until else None
