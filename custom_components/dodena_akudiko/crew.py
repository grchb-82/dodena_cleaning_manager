"""Captain and Number One: the only persons who may control the red alert and the quiet mode by voice.

A beacon shows that somebody is close to the device, not who is speaking.
"""
from .anchors import MAX_AGE, distance
from .policy import Denied
from .refusal import Refusal

CAPTAIN, FIRST_OFFICER = "captain_beacons", "first_officer_beacons"
# Titles by which the two are asked for.
SPOKEN_TITLES = {"captain": CAPTAIN, "käptn": CAPTAIN, "kapitän": CAPTAIN, "commander": FIRST_OFFICER,
                 "nummer 1": FIRST_OFFICER, "nummer eins": FIRST_OFFICER, "erster offizier": FIRST_OFFICER}
NOT_CONFIGURED = Refusal("Captain und Nummer 1 sind in AKUDIKO noch nicht festgelegt.", "NICHT EINGERICHTET")
NOT_ALLOWED = Refusal("Das darf nur der Captain oder Nummer 1.", "NICHT BERECHTIGT")
NO_BEACON = Refusal("Ich empfange hier gerade keinen Beacon.", "KEIN BEACON")
NO_ALERT = "Es ist kein Alarm aktiv."
SMOKE = Refusal("Ein Rauchmelder meldet noch Rauch. Der Alarm bleibt aktiv.", "RAUCH ERKANNT")
# Seconds; measuring pauses while somebody speaks, so the last scan may be older than usual.
RECENT = 90.0


class Crew:
    def __init__(self, management):
        self.m = management
        self.c = management.c

    def members(self, ranks: tuple[str, ...] = (CAPTAIN, FIRST_OFFICER)) -> set[str]:
        """Consented beacons of the captain and of Number One, or of only one of them."""
        options = self.c.options
        beacons = options.get("beacons", {})
        return {label for rank in ranks for label in options.get(rank, [])
                if beacons.get(label, {}).get("consent")}

    def by_title(self, name: str) -> set[str]:
        """Beacons of the person who holds a spoken title, for example "der Captain"."""
        words = [word for word in name.casefold().split() if word not in ("der", "die", "den", "dem", "unser", "unseren")]
        rank = SPOKEN_TITLES.get(" ".join(words))
        return self.members((rank,)) if rank else set()

    def closest(self, pod) -> str | None:
        """Beacon that is closest to this device at the moment; one that lies around does not count."""
        now, found, beacons = self.m.anchors.clock(), {}, self.c.options.get("beacons", {})
        for label in self.m.movement.current(beacons):
            config = beacons[label]
            at, level = self.m.anchors.heard.get((pod, label), (None, None))
            if config.get("consent") and at is not None and 0 <= now - at <= RECENT:
                found[label] = at, distance(level, config["reference"], config["exponent"])
        # Somebody who left does not compete with those who are received now.
        newest = max((at for at, _ in found.values()), default=0)
        present = {label: reach for label, (at, reach) in found.items() if newest - at <= MAX_AGE}
        return min(present, key=present.get, default=None)

    def present(self, pod, ranks: tuple[str, ...]) -> bool:
        """Whether the person closest to the device holds one of the ranks."""
        return self.closest(pod) in self.members(ranks)

    def forbidden(self, pod) -> Refusal | None:
        """Why the person closest to the device may give no orders of this kind, or None."""
        if not self.members():
            return NOT_CONFIGURED
        closest = self.closest(pod)
        if closest in self.members():
            return None
        return NOT_ALLOWED if closest else NO_BEACON

    async def red_alert(self, pod, on: bool) -> str | None:
        """Start the red alert or end any alert; a text is returned if that is not possible."""
        self.c.verify_origin(pod)
        if not on and not self.m.alert_active():
            return NO_ALERT
        if problem := self.forbidden(pod):
            return problem
        if not on and self.m.smoke_active():
            return SMOKE
        result = await self.m.broadcast("Rot" if on else "Normal")
        if not result["accepted"]:
            raise Denied("no device accepted the alert level")
        return None
