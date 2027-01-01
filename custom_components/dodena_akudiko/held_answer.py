"""Keeps back what the language model says too early.

Home Assistant speaks the words of the model while they are still being written. AKUDIKO may let the
model look again after "Dazu habe ich keine Daten.", so this sentence must not have been spoken by then,
and neither must a marker such as AKUDIKO_DENIED, even if it is misspelled.
Everything else is passed on word by word, unless another player speaks instead of the device. The last few
words are always kept back, because only the next ones show whether a time of day or a date is complete.
"""
from __future__ import annotations

import re

from .refusal import NO_DATA
from .spoken_times import LONGEST, spoken_times

MARKER = "AKUDIKO_"                                  # all of them begin like this


class HeldAnswer:
    """Stands between the talk of the model and the speech output for one request."""

    def __init__(self, chat_log, everything: bool = False):
        self.log = chat_log
        self.everything = everything                 # nothing is spoken before the whole answer is known
        self.listener = chat_log.delta_listener      # None if nothing is spoken before the end
        self.begin()

    def __enter__(self) -> HeldAnswer:
        if self.listener:
            self.log.delta_listener = self.receive
        return self

    def __exit__(self, *_error) -> None:
        self.log.delta_listener = self.listener

    def begin(self) -> None:
        self.held = ""                               # what is not spoken yet
        self.free = False                            # the message is neither this sentence nor a marker
        self.spoken = False                          # a part of it has been passed on

    def receive(self, log, delta: dict) -> None:
        if delta.get("role") or delta.get("tool_calls"):
            # The model goes on working. What was held as a marker was no answer, the rest still belongs to its words.
            if self.free and self.held:
                self.listener(log, {"content": self.held})
            self.begin()
        content = delta.get("content")
        if not content or delta.get("role", "assistant") != "assistant":
            self.listener(log, delta)
            return
        self.held += content
        begun = self.held.strip()
        self.free = self.free or not (self.everything or begun.startswith(MARKER) or MARKER.startswith(begun) or NO_DATA.startswith(begun))
        delta = {key: value for key, value in delta.items() if key != "content"}
        if self.free and (ready := self.complete_words()):
            delta["content"], self.spoken = ready, True
        if delta:
            self.listener(log, delta)

    def complete_words(self) -> str:
        """Everything but the last few words, which stay back."""
        self.held = spoken_times(self.held, complete=False)
        found = list(re.finditer(r"\S+\s*", self.held))
        end = found[-LONGEST].start() if len(found) > LONGEST else 0
        ready, self.held = self.held[:end], self.held[end:]
        return ready

    def release(self, answer: str | None) -> None:
        """Nobody looks again: what is held is replaced by the answer that AKUDIKO has made of it, or completes it."""
        rest = self.held if self.spoken else answer
        if self.held and rest:
            self.listener(self.log, {"content": spoken_times(rest)})
        self.begin()
