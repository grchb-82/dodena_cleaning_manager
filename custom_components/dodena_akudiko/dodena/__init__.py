"""Access to the other DODENA integrations: what may be asked, by whom, and who answers."""
import logging

from homeassistant.exceptions import HomeAssistantError

from ..const import SOURCES_OPTION
from ..policy import Denied
from . import sentences
from .household import HotWater, Network
from .inventory import Inventory
from .katharch import Katharch
from .learning import Mathemarch, Phase6
from .scalos import Scalos
from .soma import Soma
from .vocabulary_talk import VocabularyTalk

_LOGGER = logging.getLogger(__name__)
SOURCES = (Katharch, Inventory, Mathemarch, Phase6, Scalos, HotWater, Network, Soma)
CHOICES = [(source.key, source.title) for source in SOURCES]


class Dodena:
    def __init__(self, management):
        self.m = management
        self.c = management.c
        self.sources = {source.key: source(management) for source in SOURCES}
        self.vocabulary = VocabularyTalk(self.sources[Mathemarch.key])

    @property
    def inventory(self) -> Inventory:
        return self.sources[Inventory.key]

    def available(self) -> dict:
        """Integrations that are installed and released in the options."""
        released = self.c.options.get(SOURCES_OPTION, list(self.sources))
        return {key: source for key, source in self.sources.items() if key in released and source.installed()}

    def source(self, key: str):
        source = self.available().get(key)
        if source is None:
            raise Denied("this DODENA integration is not available")
        return source

    def refusal(self, pod: str, key: str) -> str | None:
        """Why the person at the device may not ask, or None if it is allowed."""
        self.c.verify_origin(pod)
        source = self.source(key)
        return self.m.private_talk.refusal(pod, source.ranks) if source.ranks else None

    async def read(self, pod: str, key: str, about: str | None = None) -> dict:
        """Facts for the language model."""
        if problem := self.refusal(pod, key):
            return {"say": problem}
        return await self.source(key).read(about)

    async def answer(self, pod: str, text: str) -> str | None:
        """Answer to a fixed question, or None if the language model has to decide."""
        if Mathemarch.key in self.available() and (reply := await self.vocabulary.answer(pod, text)) is not None:
            return reply
        if Katharch.key in self.available() and (reply := self.sources[Katharch.key].robots.answer(text)) is not None:
            return self.refusal(pod, Katharch.key) or reply
        if (command := sentences.command(text)) is None:
            return None
        key, question, *arguments = command
        found = self.available()
        # A bottle on the scale and the stock in the house belong to the same question.
        keys = [k for k in ("scalos", "inventory") if k in found] if key == "stock" else [key] if key in found else []
        answers = []
        for k in keys:
            if problem := self.refusal(pod, k):
                return problem
            try:
                answers.append(await getattr(found[k], question)(pod, *arguments))
            except HomeAssistantError as err:
                _LOGGER.warning("%s could not answer: %s", found[k].title, err)
        return " ".join(answer for answer in answers if answer) or None
