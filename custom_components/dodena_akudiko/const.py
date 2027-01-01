"""Shared protocol and configuration constants."""

DOMAIN = "dodena_akudiko"
VERSION = "0.7.18"  # as in manifest.json
API_ID = DOMAIN
NAME = "DODENA AKUDIKO – Raumsteuerung"
PROFILE_NAME = "AKUDIKO Profil"
REQUEST_NAME = "AKUDIKO Temperaturanforderung"
DENIAL_NAME = "AKUDIKO Sprachsteuerung abgelehnt"
THERMOSTAT_CONFIG_NAME = "Raum Thermostat Entity-ID"
TEMPERATURE_CONFIG_NAME = "Raum Temperaturfuehler Entity-ID"
CLIMATE_NOTICE_NAME = "AKUDIKO Raumklima Hinweis"
REASON_NAME = "AKUDIKO Ablehnungsgrund"
# Events of the display; a preset is named by its place in the list of the thermostat.
MAX_PRESETS = 8
PRESET_REQUESTS = {f"preset_{number}": number - 1 for number in range(1, MAX_PRESETS + 1)}
CLIMATE_REQUESTS = frozenset({"increase", "decrease", "turn_on", "turn_off", *PRESET_REQUESTS})
MEASUREMENT_NAME = "AKUDIKO Anker Messwerte"
BEACON_LIST_NAME = "AKUDIKO Beacon Liste"
LOCATION_VIEW_NAME = "AKUDIKO Ortung Ansicht"
LOCATION_PLAN_NAME = "AKUDIKO Ortung Plan"
LOCATION_POSITION_NAME = "AKUDIKO Ortung Position"
LOCATION_TARGET_NAME = "AKUDIKO Ortung Ziel"
FAST_SCAN_NAME = "AKUDIKO Schnellmessung"
WEATHER_NAME = "AKUDIKO Wetter"
WEATHER_HOURS_NAME = "AKUDIKO Wetter Stunden"
WEATHER_DAYS_NAME = "AKUDIKO Wetter Tage"
WARNINGS_NAME = "AKUDIKO Warnungen"
WARNING_BUTTON_NAME = "AKUDIKO Warnung melden"
LEARNING_NAME = "AKUDIKO Lernplan"
TASKS_NAME = "AKUDIKO Lernaufgaben {}"      # one for each child, from 1
CALENDAR_NAME = "AKUDIKO Kalender {}"        # one for each day, 1 is today
REMINDER_NAME = "AKUDIKO Erinnerung"
NIGHT_NAME = "Night Mode"
PRIVATE_NAME = "Private Mode"
GREETING_NAME = "AKUDIKO Begruessung"
GREETING_OPEN_NAME = "AKUDIKO Begruessung offen"
SCREEN_NAME = "AKUDIKO Bildschirm"
# Options of the pod's select entity, in the order of its pages.
LOCATION_SCREEN = "Ortung"
CAMERA_SCREEN = "Kamera"
RADIO_SCREEN = "Radio"
SCREENS = ("Uhr", "Raumklima", "Wecker", LOCATION_SCREEN, "Wetter", "Warnungen", "Mathemarch", "Kalender",
           CAMERA_SCREEN, RADIO_SCREEN, "Anker", "Mikrofontest", "Über")
DENIED = "AKUDIKO_DENIED"
UNCLEAR = "AKUDIKO_UNCLEAR"                 # only from the language model, never sent to a device
CONFIRMED = "AKUDIKO_OK"
ELSEWHERE = "AKUDIKO_ELSEWHERE"             # another player gives the answer, see output.py
AGENT_OPTION = "conversation_agent"
SPEECH_OPTION = "speech_output"             # engine behind the own voice, see tts.py
VOICE_LOG_OPTION = "voice_log"
ANNOUNCE_OPTION = "announce_from"
QUIET_OPTION = "quiet_mode"                # devices, hours and entity of the quiet mode
LOCATION_USERS_OPTION = "location_users"
SOURCES_OPTION = "dodena_sources"
PERSONS_OPTION = "persons"                  # person -> code, private quarters and calendars
CALENDARS_OPTION = "calendars"
NEW_EVENTS_OPTION = "calendar_for_new_events"
REMINDERS_OPTION = "reminders"              # calendar -> lead time and evening before
DAYLIGHT_OPTION = "daylight_lux"
DOORBELL_OPTION = "doorbell"
CAMERAS_OPTION = "cameras"                 # camera -> name, section and devices that show it
LIGHT_SWITCHES_OPTION = "light_switches"    # switches whose load is a lamp
CONFIRM_VOLUME_NAME = "Bestaetigungston Lautstaerke"
MAX_EVENT_AGE = 5
IP_NAME = "AKUDIKO IP Adresse"
CALL_ACTION = "akudiko_call"
RINGING_ACTION = "akudiko_ringing"
NEAREST_ACTION = "akudiko_nearest"
TOGETHER_NAME = "AKUDIKO Zwei im Raum"      # another device in the room listens as well, see nearest.py
WAKE_SWITCH_NAME = "Computer Aktivierungswort"
TRANSFER_ACTION = "akudiko_transfer"
TRAINING_NAME = "AKUDIKO Anlernen"
MODEL_NAME = "AKUDIKO Aktivierungswort Modell"
TRANSIT_OPTION = "transit"                 # whether DB Info and the timetable service may be asked
ENERGY_OPTION = "energy_dashboard"         # whether the energy dashboard may be asked
REPOSITORY = "grchb-82/akudiko"             # on GitHub; the firmware is loaded from there
BRIEFING_OPTION = "briefing"               # person -> when and what the briefing of the day tells
MEANINGS_OPTION = "meanings"          # helper -> what "on" and "off" mean and which of them is "done"
PHONE_KEYS_NAME = "AKUDIKO iPhone Schluessel"
ANCHOR_KEY_NAME = "AKUDIKO Anker Schluessel"    # public key of a further anchor, see sealing.py
PHONE_KEYS_ACTION = "akudiko_phone_keys"
DOORBELL_NAME = "AKUDIKO Klingel"
DOORBELL_STATE_NAME = "AKUDIKO Klingel Muster"     # what a device knows, see doorbell_patterns.py
BATTLE_NAME = "AKUDIKO Gefecht"
BATTLE_KEYS_NAME = "AKUDIKO Gefecht Taste"
BATTLE_KEYS = frozenset({"phaser", "torpedo", "shields", "evade", "next"})
BATTLE_FREQUENCY_NAME = "AKUDIKO Gefecht Frequenz"
BATTLE_SHIP_NAME = "AKUDIKO Gefecht Schiff"
DESIGN_NAME = "AKUDIKO Design"
CAMERA_VIEW_NAME = "AKUDIKO Kamera Ansicht"
CAMERA_TARGET_NAME = "AKUDIKO Kamera Ziel"
RADIO_OPTION = "radio"                     # search terms, exclusions and where to look
RADIO_PLAYER = "Radio"
RADIO_NAME = "AKUDIKO Radio"
RADIO_TERMS_NAME = "AKUDIKO Radio Begriffe"
RADIO_CHOICE_NAME = "AKUDIKO Radio Auswahl"
RADIO_KEYS_NAME = "AKUDIKO Radio Taste"
RADIO_OUTPUT_NAME = "AKUDIKO Radio Ausgabe"      # what another player does, see output.py
RADIO_KEYS = frozenset({"play", "stop", "next", "previous", "ended", "louder", "quieter",
                        "talk", "talked"})      # a dialogue begins and ends
OUTPUT_OPTION = "output"                   # of a device: player that takes over answers and the radio
BUSY_TIMEOUT = 10  # seconds a voice command waits for others of the same sentence
# Deliberately narrow direct-control surface. No arbitrary service, scripts, locks, alarm panels,
# groups, device/area targets, configuration or administrative APIs.
WRITE_DOMAINS = frozenset({"light", "switch", "climate", "input_boolean", "select", "input_select",
                           "number", "input_number", "cover", "fan", "media_player", "scene", "todo"})
READ_DOMAINS = WRITE_DOMAINS | {"sensor", "binary_sensor"}
BLOCKED_PLATFORMS = frozenset({
    "group", "universal", "homeassistant", "automation", "script",
    "scene", "toggle", "virtual", "helpers",
})
# These helpers act on something else. As with entities without a device, only
# an individual release counts, never the release of a whole domain.
# Covers that let somebody into the house are never moved by voice.
SECURED_COVERS = frozenset({"garage", "gate", "door"})
INDIRECT_PLATFORMS = frozenset({"template", "switch_as_x"})
