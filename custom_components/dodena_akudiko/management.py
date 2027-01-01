"""Coordinator helpers for opt-in anchor measurements, alarms and status."""
import asyncio
import logging
import math
import re
from datetime import datetime, timezone
from functools import lru_cache

from .alarms import STATUS_NAME as ALARM_STATUS, Alarms
from .alert_question import AlertQuestion
from .anchors import Anchors, distance
from .authorization import Authorizations
from .battle import Battles
from .beacons import IBEACON, IPHONE, decode_measurements, encode_list, ibeacon_payload
from .building import coordinates_of
from .briefing import Briefing
from .calls import Calls
from .car import Car
from .cameras import Cameras
from .const import BEACON_LIST_NAME, MEASUREMENT_NAME
from .crew import Crew
from .daylight import Daylight
from .dodena import Dodena
from .doorbell import Doorbell
from .energy import Energy
from .forecast import WeatherReport
from .family_calendar import FamilyCalendar
from .filter_comparison import FilterComparison
from .greeting import Greeting
from .heard_names import HeardNames
from .history import History
from .learning import LearningPlan
from .lists import Lists
from .location import Location
from .meanings import Meanings
from .messages import Messages
from .movement import Movement
from .named_helpers import NamedHelpers
from .named_lamps import NamedLamps
from .named_sensors import NamedSensors
from .nearest import Nearest
from .nina import Nina
from .openings import Openings
from .outcome import Outcomes
from .output import Output
from .own_volume import OwnVolume
from .personal_reminders import PersonalReminders
from .phones import Phones
from .policy import Denied
from .presence import Presence
from .private_talk import PrivateTalk
from .quiet_time import QuietTime
from .radio import Radio
from .reachability import Reachability
from .recent_actions import RecentActions
from .reminders import Reminders
from .room_temperature import RoomTemperature
from .school import School
from .scope import Scope
from .thermostat import Thermostats
from .talk import Talk
from .transit import Transit
from .voice_code import VoiceCodes
from .wake_word import WakeWord

_LOGGER = logging.getLogger(__name__)
SUMMARY = "AKUDIKO Anker Status"
AUTH_STATUS = "AKUDIKO Autorisierung Status"
ALERT = "AKUDIKO Alarmstufe"
BEACON = "AKUDIKO Wecker Beacon-ID"
REMOTE = "AKUDIKO Beacon Wecker ausloesen"
ACK = "AKUDIKO Beacon Wecker bestaetigt"
MEASURING = "AKUDIKO Anker Messung"
MAC = re.compile(r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}\Z")
LABEL = re.compile(r"[a-z0-9_-]{1,48}\Z")


class Management:
    def __init__(self, coordinator):
        self.c = coordinator
        self.anchors = Anchors()
        self.alarms = Alarms(self)
        self.auth = Authorizations()
        self.location = Location(self)
        self.presence = Presence(self)
        self.movement = Movement(self)
        self.weather = WeatherReport(self)
        self.calls = Calls(self)
        self.greeting = Greeting(self)
        self.crew = Crew(self)
        self.alert_question = AlertQuestion(self)
        self.codes = VoiceCodes(self)
        self.quiet_time = QuietTime(self)
        self.nina = Nina(self)
        self.learning = LearningPlan(self)
        self.private_talk = PrivateTalk(self)
        self.scope = Scope(self)
        self.outcomes = Outcomes()
        self.thermostats = Thermostats(self)
        self.lists = Lists(self)
        self.meanings = Meanings(self)
        self.named_helpers = NamedHelpers(self)
        self.named_lamps = NamedLamps(self)
        self.named_sensors = NamedSensors(self)
        self.openings = Openings(self)
        self.car = Car(self)
        self.heard_names = HeardNames(self)
        self.reachability = Reachability(self)
        self.room_temperature = RoomTemperature(self)
        self.recent = RecentActions(self)
        self.own_volume = OwnVolume(self)
        self.dodena = Dodena(self)
        self.history = History(self)
        self.energy = Energy(self)
        self.transit = Transit(self)
        self.talk = Talk(self)
        self.calendar = FamilyCalendar(self)
        self.reminders = Reminders(self)
        self.personal_reminders = PersonalReminders(self)
        self.messages = Messages(self)
        self.daylight = Daylight(self)
        self.wake_word = WakeWord(self)
        self.nearest = Nearest(self)
        self.filter_comparison = FilterComparison(self)
        self.phones = Phones(self)
        self.doorbell = Doorbell(self)
        self.cameras = Cameras(self)
        self.battles = Battles(self)
        self.output = Output(self)
        self.radio = Radio(self)
        self.school = School(self)
        self.briefing = Briefing(self)
        self.cancel_bluetooth = []
        self.routing = set()
        self.alert_level = "Normal"
        self.alert_managed = False
        self.alert_lock = asyncio.Lock()
        self.summary_lock = asyncio.Lock()

    def clear(self):
        for cancel in self.cancel_bluetooth:
            cancel()
        self.cancel_bluetooth.clear()
        self.auth.clear()
        self.codes.clear()
        self.wake_word.clear()
        self.nearest.clear()
        self.doorbell.clear()
        self.cameras.clear()
        self.battles.clear()
        self.radio.clear()
        self.talk.clear()
        self.filter_comparison.clear()
        self.anchors.clear({label for label,b in self.c.options.get("beacons",{}).items() if b.get("consent")})
        self.location.clear()
        self.weather.clear()

    def authorized_areas(self, pod):
        return frozenset(area for area in self.c.options.get("private_areas", [])
                         if self.auth.valid(pod, area))

    def own_areas(self, pod):
        """Private quarters whose owner is authorized at a device; their values may be read there."""
        return frozenset(self.codes.own(self.codes.granted(pod), "areas"))

    def classify_grant(self,pod,area):
        origin=self.c.verify_origin(pod)
        if area==origin or area not in self.c.options.get("private_areas",[]) or area in self.c.options.get("shared_areas",[]):
            raise Denied("not a remote private area")

    async def set_pod_entity(self,pod,domain,name,service,**data):
        from .coordinator import pod_entity
        self.c.verify_station(pod)
        entity=pod_entity(self.c.hass,pod,domain,name)
        state=self.c.hass.states.get(entity) if entity else None
        # "unknown" is the regular state of a text that was never written and of
        # a button that was never pressed. Only "unavailable" means unreachable.
        if not state or state.state=="unavailable":
            raise Denied("pod endpoint unavailable")
        async with asyncio.timeout(3):
            await self.c.hass.services.async_call(domain,service,{"entity_id":entity,**data},blocking=True)

    def pod_action(self,pod,name):
        """Name of an ESPHome action of a pod; None if its firmware does not offer it."""
        from homeassistant.helpers import device_registry as dr
        device=dr.async_get(self.c.hass).async_get(pod)
        entry=self.c.hass.config_entries.async_get_entry(device.config_entry_id) if device else None
        if not entry or entry.domain!="esphome" or not (node:=entry.data.get("device_name")):
            return None
        action=f"{node.replace('-','_')}_{name}"
        return action if self.c.hass.services.has_service("esphome",action) else None

    async def run_pod_action(self,pod,name,**data):
        """Run an ESPHome action of a pod."""
        self.c.verify_station(pod)
        action=self.pod_action(pod,name)
        if action is None:
            raise Denied("pod endpoint unavailable")
        async with asyncio.timeout(3):
            await self.c.hass.services.async_call("esphome",action,data,blocking=True)

    def state(self,pod,domain,name):
        from .coordinator import pod_entity
        entity=pod_entity(self.c.hass,pod,domain,name)
        state=self.c.hass.states.get(entity) if entity else None
        return state.state if state else ""

    def quiet(self,pod):
        """Neither a house alert nor an alarm clock is active."""
        return self.state(pod,"select",ALERT)=="Normal" and self.state(pod,"sensor",ALARM_STATUS)=="Idle"

    async def status(self,pod,label):
        try:
            await self.set_pod_entity(pod,"text",AUTH_STATUS,"set_value",value=label)
        except Exception:
            _LOGGER.debug("Could not display authorization status")

    def start_bluetooth(self):
        # No scanning or address callbacks until a source and consented beacon are configured.
        options=self.c.options
        if not options.get("pi_anchor") or not options.get("beacons"):
            return
        if "bluetooth" not in self.c.hass.config.components:
            return
        from homeassistant.components import bluetooth
        from homeassistant.core import callback
        for label, config in options["beacons"].items():
            if not config.get("consent"):
                continue
            if config.get("kind")==IBEACON:
                self._follow(label,{"manufacturer_id":76,"manufacturer_data_start":[0x02,0x15,*ibeacon_payload(config)]})
                continue
            if config.get("kind")==IPHONE:
                self._follow(label,{},self._phone_filter(config))
                continue
            address=config.get("address","")
            if not MAC.fullmatch(address):
                continue
            @callback
            def received(info, beacon=label):
                self.record_pi(info,beacon)
            try:
                self.cancel_bluetooth.append(bluetooth.async_register_advertisement_callback(
                    self.c.hass,received,address))
            except (AttributeError,RuntimeError,ValueError):
                _LOGGER.warning("Bluetooth anchor callback unavailable")

    @staticmethod
    def _phone_filter(config):
        """Whether an address belongs to an iPhone. Every address is calculated only once."""
        from bluetooth_data_tools import get_cipher_for_irk, resolve_private_address
        cipher=get_cipher_for_irk(bytes.fromhex(config["irk"]))
        return lru_cache(maxsize=512)(lambda address: resolve_private_address(cipher,address))

    def _follow(self,label,sender,belongs=lambda address: True):
        """Record an iBeacon or iPhone at the Pi, also after it has changed its address."""
        from homeassistant.components import bluetooth
        from homeassistant.core import callback
        current={"address":None,"cancel":None}

        @callback
        def received(info):
            self.record_pi(info,label)

        @callback
        def found(info,_change):
            if not belongs(info.address):
                return
            # HA reports only new contents here, so follow the address for every packet.
            if info.address!=current["address"]:
                stop()
                current["cancel"]=bluetooth.async_register_advertisement_callback(self.c.hass,received,info.address)
                current["address"]=info.address
            received(info)

        @callback
        def stop():
            if current["cancel"]:
                current["cancel"]()
            current.update(address=None,cancel=None)

        matcher={"connectable":False,**sender}
        try:
            cancel=bluetooth.async_register_callback(self.c.hass,found,matcher,bluetooth.BluetoothScanningMode.PASSIVE)
        except (AttributeError,RuntimeError,ValueError):
            _LOGGER.warning("Bluetooth anchor callback unavailable")
            return
        self.cancel_bluetooth.extend((cancel,stop))

    def record_pi(self,info,beacon):
        config=self.c.options.get("pi_anchor",{})
        if not self.c.active or info.source!=config.get("source") or not self.c.options.get("beacons",{}).get(beacon,{}).get("consent"):
            return
        # HA may replay cached advertisements after setup; accept only fresh hardware timestamps.
        stamp=getattr(info,"time",None)
        if stamp is not None and (not isinstance(stamp,(int,float)) or not 0 <= self.anchors.clock()-stamp <= 5):
            return
        # The per-advertisement API reports new packets; limit smoothing updates
        # to one per second per beacon, not the advertiser's packet frequency.
        prior=self.anchors.samples.get(("ha-pi",beacon))
        if prior and self.anchors.clock()-prior.received<1:
            return
        self.anchors.record("ha-pi",beacon,coordinates_of(config),float(info.rssi),config.get("rssi_offset",0))

    def record_station(self,pod,state):
        """Measurement of a pod or of a further anchor."""
        from .coordinator import pod_entity
        try:
            self.c.verify_station(pod)
            if pod_entity(self.c.hass,pod,"sensor",MEASUREMENT_NAME)!=state.entity_id:
                return
            if self.state(pod,"switch",MEASURING)!="on":
                return
            further=self.c.options.get("anchors",{})
            cfg=further[pod] if pod in further else self.c.options["pods"][pod]
            age=(datetime.now(timezone.utc)-state.last_updated).total_seconds()
            if not 0<=age<=5:
                return
            for beacon,rssi in decode_measurements(state.state,self.c.options.get("beacons",{})).items():
                self.anchors.record(pod,beacon,coordinates_of(cfg),rssi,cfg.get("rssi_offset",0))
            if pod not in further:
                self.greeting.check(pod)
        except (Denied,TypeError,ValueError):
            return

    async def update_summaries(self, now=None):
        if not self.c.active or self.summary_lock.locked():
            return
        async with self.summary_lock:
            if self.smoke_active():
                self.alert_level="Rot"
                self.alert_managed=True
            if self.alert_managed:
                # A disconnected/rebooted pod can rejoin an active alert.
                async with self.alert_lock:
                    for pod in self.c.options.get("pods",{}):
                        if self.state(pod,"select",ALERT)!=self.alert_level:
                            try:
                                await self.set_pod_entity(pod,"select",ALERT,"select_option",option=self.alert_level)
                            except Exception:
                                _LOGGER.debug("Could not reconcile alert endpoint")
            await self._update_summaries()
        await self.movement.load()
        self.movement.update()
        self.presence.update()
        await self.location.update()
        await self.weather.update()
        self.quiet_time.update()
        await self.nina.update()
        await self.learning.update()
        self.codes.update()
        await self.calendar.update()
        await self.reminders.update()
        await self.personal_reminders.update()
        await self.messages.update()
        await self.daylight.update()
        await self.phones.update()
        await self.wake_word.update()
        await self.nearest.update()
        await self.doorbell.update()
        await self.cameras.update()
        await self.radio.update()
        await self.briefing.update()
        self.filter_comparison.update()

    async def _update_summaries(self):
        beacons=self.c.options.get("beacons",{})
        for pod in self.c.options.get("pods",{}):
            # A restarted pod reports "unknown" and receives the list again.
            await self.sync_text(pod,BEACON_LIST_NAME,encode_list(beacons,self.phones.supported(pod)))
            await self.sync_text(pod,SUMMARY,self.anchor_summary(pod))
        for anchor in self.c.options.get("anchors",{}):
            await self.sync_text(anchor,BEACON_LIST_NAME,encode_list(beacons,self.phones.supported(anchor)))

    def offers(self,pod,domain,name):
        """Whether the firmware of a device has an entity; older versions lack the newest ones."""
        from .coordinator import pod_entity
        return pod_entity(self.c.hass,pod,domain,name) is not None

    async def sync_text(self,pod,name,value):
        """Write a pod text only if the pod does not already report this value."""
        if self.state(pod,"text",name)==value:
            return
        try:
            await self.set_pod_entity(pod,"text",name,"set_value",value=value)
        except Exception:
            _LOGGER.debug("Pod text endpoint unavailable: %s",name)

    def reference_level(self,pod,beacon):
        """Latest scan mean of one beacon at one pod, corrected by the pod offset."""
        sample=next((s for s in self.anchors.fresh(beacon) if s.anchor==pod),None)
        return round(sample.rssi+sample.offset,1) if sample else None

    async def release_pod(self,pod):
        """Stop beacon measurements of a pod that is about to be removed."""
        await self.sync_text(pod,BEACON_LIST_NAME,"")
        await self.location.release(pod)

    async def release_anchor(self,anchor):
        """Stop beacon measurements of an anchor that is about to be removed."""
        await self.sync_text(anchor,BEACON_LIST_NAME,"")

    def anchor_summary(self,pod):
        """Return ``status|beacon|distance|count`` for the pod display.

        Reads only this pod's own measurements and contains no position.
        """
        beacons={label:b for label,b in self.c.options.get("beacons",{}).items() if b.get("consent")}
        measuring=self.state(pod,"switch",MEASURING)=="on"
        samples=[s for s in self.anchors.fresh() if s.anchor==pod and s.beacon in beacons] if measuring else []
        nearest=max(samples,key=lambda s:s.mean+s.offset,default=None)
        calibration=beacons.get(nearest.beacon,{}) if nearest else {}
        beacon_calibrated=(calibration.get("calibrated") if nearest
                           else any(b.get("calibrated") for b in beacons.values()))
        # Name the first missing step; reception does not affect calibration.
        if not beacons:
            status="Kein Beacon"
        elif not self.c.options["pods"][pod].get("coordinates"):
            status="Nicht vermessen"
        elif not beacon_calibrated:
            status="Beacon offen"
        else:
            status="Kalibriert"
        reach=""
        if nearest and calibration.get("calibrated"):
            meters=distance(nearest.mean+nearest.offset,calibration["reference"],calibration["exponent"])
            reach=f"{min(meters,99.9):.1f}".replace(".",",")
        return "|".join((status,nearest.beacon[:14] if nearest else "",reach,str(len(beacons))))

    async def route_alarm(self,pod,stamp):
        if pod in self.routing:
            return
        self.routing.add(pod)
        try:
            self.c.verify_origin(pod)
            beacon=self.state(pod,"text",BEACON)
            opts=self.c.options
            config=opts.get("beacons",{}).get(beacon,{})
            if not config.get("consent") or config.get("owner_pod")!=pod:
                return
            for sample in self.anchors.fresh(beacon):
                if sample.anchor!="ha-pi" and self.state(sample.anchor,"switch",MEASURING)!="on":
                    self.anchors.samples.pop((sample.anchor,beacon),None)
            position=self.anchors.position(beacon,config)
            if position is None:
                return
            candidates=[]
            for dest,cfg in opts.get("pods",{}).items():
                # Include the origin in proximity ranking: if it is closest,
                # local ringing is correct rather than routing to a farther room.
                if not cfg.get("coordinates"):
                    continue
                try:
                    self.c.verify_origin(dest)
                except Denied:
                    continue
                candidates.append((math.dist(position,cfg["coordinates"]),dest))
            candidates.sort()
            if not candidates or candidates[0][0]>2.0 or (len(candidates)>1 and candidates[1][0]-candidates[0][0]<1.5):
                return
            dest=candidates[0][1]
            if dest==pod or dest not in config.get("alarm_pods",[]):
                return
            if self.state(dest,"select",ALERT)!="Normal" or self.state(dest,"sensor",ALARM_STATUS)!="Idle":
                return
            if (datetime.now(timezone.utc)-stamp).total_seconds()>2 or self.state(pod,"sensor",ALARM_STATUS)!="Routing":
                return
            # Only acknowledge after the recipient actually enters its ringing state.
            # Recheck administrator settings just before routing.
            if self.c.options!=opts or not self.c.active:
                return
            await self.set_pod_entity(dest,"button",REMOTE,"press")
            for _ in range(12):
                if self.state(dest,"sensor",ALARM_STATUS)=="Remote":
                    if (self.c.active and self.c.options==opts and
                        (datetime.now(timezone.utc)-stamp).total_seconds()<4 and
                        self.state(pod,"sensor",ALARM_STATUS)=="Routing"):
                        await self.set_pod_entity(pod,"button",ACK,"press")
                    return
                await asyncio.sleep(.2)
        except Exception:
            _LOGGER.debug("Beacon alarm routing unavailable; local fallback remains armed")
        finally:
            self.routing.discard(pod)

    def alert_active(self):
        """A house alert is active on at least one device."""
        return self.alert_level!="Normal" or any(
            self.state(pod,"select",ALERT) in ("Gelb","Rot") for pod in self.c.options.get("pods",{}))

    def smoke_active(self):
        for entity in self.c.options.get("smoke_sources",[]):
            state=self.c.hass.states.get(entity)
            if state and state.attributes.get("device_class")=="smoke" and state.state=="on":
                return True
        return False

    async def broadcast(self,level):
        async with self.alert_lock:
            return await self._broadcast(level)

    async def _broadcast(self,level):
        if not self.c.active:
            raise Denied("integration unloaded")
        if level!="Rot" and self.smoke_active():
            raise Denied("smoke alarm active")
        self.alert_level=level
        self.alert_managed=True
        # Broadcast in parallel so an offline pod cannot delay all others.
        async def send(pod):
            try:
                await self.set_pod_entity(pod,"select",ALERT,"select_option",option=level)
                return True
            except Exception:
                return False
        pods=list(self.c.options.get("pods",{}))
        result=await asyncio.gather(*(send(pod) for pod in pods))
        # Optional explicitly selected corridor strips. Do not turn them off on reset,
        # since the user may still need light for evacuation.
        lights_ok=True
        if level!="Normal":
            for entity in self.c.options.get("alarm_lights",[]):
                if not entity.startswith("light."):
                    continue
                try:
                    await self.c.hass.services.async_call("light","turn_on",{"entity_id":entity,"brightness_pct":100},blocking=True)
                except Exception:
                    lights_ok=False
        return {"requested":len(pods),"accepted":sum(result),"lights_accepted":lights_ok}
