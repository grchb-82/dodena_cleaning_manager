# DODENA AKUDIKO

- ESPHome desktop firmware: **0.7.17**
- Home Assistant custom integration: **0.7.18**

Ein gemeinsames ESPHome-Paket, ein individuelles Geräteprofil pro AKUDIKO und eine lokale Home-Assistant-Integration zur zentralen Raumverwaltung.

## 1. Firmware installieren

Voraussetzungen: ESPHome 2026.11.2 oder neuer, Home Assistant Core 2026.12 oder neuer für die Integration.

1. Im ESPHome-Konfigurationsordner den Ordner `akudiko/assets/` anlegen. Diese Dateien sind **nicht auf GitHub** und müssen dort liegen: `wake.wav`, `test-tone.wav`, `computer.json`, `computer_en.json` und die darin genannten TFLite-Modelle.
2. Je Gerät ein kleines YAML-Profil nach dem Muster `esphome/akudiko-wohnzimmer.yaml` anlegen, mit eindeutigem Namen und eigenen API- und OTA-Secrets in der privaten `secrets.yaml`. Die Firmware lädt ESPHome selbst von GitHub.
3. Gerät flashen, in Home Assistant hinzufügen und ihm seinen Bereich zuweisen.

### Firmware von GitHub laden

Dieser Abschnitt im Geräteprofil holt bei jedem Bauen den aktuellen Stand:

```yaml
packages:
  firmware:
    url: https://github.com/grchb-82/akudiko
    ref: main
    path: esphome/akudiko
    files: [firmware.yaml]
    refresh: 0s
```

- **Neue Version installieren:** in ESPHome **Install → Wirelessly** drücken oder das Update am Gerät in Home Assistant starten (Abschnitt 5).
- **Auf einer Version bleiben oder zurückgehen:** statt `main` den vollständigen Commit-Hash dieser Version eintragen.
- **Ohne Internet** baut ESPHome mit dem zuletzt geladenen Stand.
- Eigene Töne im Profil angeben, z. B. unter `substitutions:` die Zeile `call_sound: akudiko/assets/mein-anruf.wav`. Solche Pfade gelten ab dem ESPHome-Konfigurationsordner.
- Wer die Firmware lieber kopiert, legt den Ordner `esphome/akudiko/` in den ESPHome-Konfigurationsordner und schreibt `firmware: !include akudiko/firmware.yaml`.

## 2. Integration installieren

Kopiere `custom_components/dodena_akudiko/` nach `/config/custom_components/dodena_akudiko/` in Home Assistant und starte Home Assistant neu. Füge anschließend unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** „DODENA AKUDIKO“ hinzu. Die ESPHome-Integration bleibt installiert.

Das Repository ist für die HACS-Verzeichnisstruktur vorbereitet. Für HACS-Veröffentlichung müssen die tatsächlichen GitHub-Adressen der Dokumentation und des Issue-Trackers sowie der Repository-Codeowner im Manifest ergänzt werden. Ohne diese Angaben manuell installieren.

## 3. Raumverwaltung

Öffne die Optionen der AKUDIKO-Integration:

1. **Raumfreigaben und Privatquartiere:** Alle Räume, die von AKUDIKO gesteuert werden dürfen, explizit als gemeinschaftlich oder privat klassifizieren. Alle übrigen Räume bleiben gesperrt. Markiere auch Privatquartiere, die noch keinen AKUDIKO haben.
2. **Entitäten freigeben:** Optional können die gewünschten direkten Gerätedomänen automatisch freigegeben werden. Einzelne Entitäten lassen sich zusätzlich freigeben oder explizit sperren; Sperren haben immer Vorrang. Möglich sind Lampen, Schalter, Thermostate, Rollos, Ventilatoren, Fernseher und Musikspieler, Sensoren, Auswahllisten (Dropdowns), Zahlenwerte, Szenen und Listen. Entitäten ohne Gerät, z. B. Helfer, Template-Entitäten und virtuelle Thermostate, sind ebenfalls möglich, siehe unten. Lichtgruppen sind mit Einzelfreigabe möglich (Abschnitt 4). Andere Gruppen, Skripte, Automationen, Schlösser, Alarmanlagen, Konfigurationsentitäten und Administratoraktionen sind nicht Teil dieser API. Kontrolliere, dass ausgewählte Schalter keine raumübergreifenden Automationen auslösen.
3. **AKUDIKO hinzufügen oder bearbeiten:** Wähle das ESPHome-Gerät „AKUDIKO Wohnzimmer“. Der gewählte Raum muss mit der Gerätezuordnung in Home Assistant übereinstimmen. In einem Raum sind zwei AKUDIKOs möglich, siehe „Zwei AKUDIKOs in einem Raum“ in Abschnitt 6. Die Ankerkoordinaten zunächst deaktiviert lassen, bis sie vermessen sind.
4. **Temperaturfühler und Thermostat** werden am AKUDIKO eingestellt: In den Geräteeinstellungen des ESPHome-AKUDIKOs „Raum Temperaturfuehler Entity-ID“ (`sensor.…`) und „Raum Thermostat Entity-ID“ (`climate.…`) eintragen und „Raumzuordnung uebernehmen“ drücken; der AKUDIKO startet neu. Beide Felder sind optional. Damit Minus/Plus am Display wirken, muss das Thermostat im selben Bereich wie der AKUDIKO liegen und unter „Entitäten freigeben“ freigegeben sein.

### Rollos, Medien, Ventilatoren, Szenen und Listen

| Typ | Freigabe | Möglich |
|---|---|---|
| Rollos (`cover`) | Gerätetyp oder einzeln | Öffnen, schließen, anhalten, Position |
| Fernseher, Musik (`media_player`) | Gerätetyp oder einzeln | Ein, aus, Wiedergabe, Pause, Titel, Lautstärke, Quelle |
| Ventilatoren (`fan`) | Gerätetyp oder einzeln | Ein, aus, Geschwindigkeit |
| Szenen (`scene`) | Nur einzeln | Aktivieren |
| Listen (`todo`) | Einzeln; mit Bereich genügt der Gerätetyp | Vorlesen, eintragen, abhaken, löschen |

- Garagentore, Tore und Türen lassen sich abfragen, aber nie per Sprache bewegen. Schlösser und Alarmanlagen kennt AKUDIKO gar nicht.
- Eine Szene bleibt gesperrt, wenn sie ein Schloss, ein Tor, ein gesperrtes Gerät oder ein Gerät in einem fremden Privatquartier enthält. Nennt eine Szene ihre Geräte nicht, z. B. bei Philips Hue, kann AKUDIKO das nicht prüfen.
- Gekoppelte Lautsprecher gehören zusammen: Alle müssen in Räumen stehen, die der AKUDIKO steuern darf.

### Entitäten ohne Gerät

1. Die Entität braucht eine eindeutige ID. Über die Oberfläche angelegte Helfer haben sie immer, in YAML angelegte Entitäten nur mit `unique_id`.
2. In den Einstellungen der Entität den **Bereich** wählen. Ohne Gerät ist das die einzige Raumangabe. Ohne Bereich gehört sie zum ganzen Haus: Dann muss sie einzeln freigegeben sein und ist an jedem AKUDIKO erreichbar, auch in Privatquartieren.
3. In AKUDIKO unter „Entitäten freigeben“ freigeben:

| Zweck | Nötige Freigabe |
|---|---|
| Lesen, z. B. „Wer hat Mülldienst?“ aus einem Dropdown | Gerätetyp genügt, hier `input_select` |
| Ändern | Entität **einzeln** auswählen |

**Dropdowns mit Namen oder anderen Wörtern** beantwortet AKUDIKO direkt, wenn der Name oder ein Alias des Helfers im Satz vorkommt. Den Alltagsnamen deshalb in Home Assistant als Alias eintragen, z. B. „Mülldienst“ für „Müllzuständigkeit“:

| Gesagt | Antwort |
|---|---|
| „Wer hat Mülldienst?“, „Wer bringt den Müll raus?“ | „Lukas.“ |
| „Wer ist mit der Spülmaschine dran?“ | „Anna.“, wenn der Helfer z. B. „Zuständigkeit Spülmaschine“ heißt |
| „Was steht bei Müllzuständigkeit?“ | „Müllzuständigkeit: Lukas.“ |

AKUDIKO kennt nur den jetzigen Wert. Fragen nach morgen oder gestern beantwortet das Sprachmodell.

 Soll ein Helfer auch nicht gelesen werden, ihn sperren. Ausnahme beim Ändern: Ein Schalter oder eine Steckdose, als Licht angezeigt („Als anderen Gerätetyp anzeigen“), gehört zu seinem Gerät und wird wie eine Lampe behandelt.

**Messwerte mit Namen:** Auch Zahlen und Zeitpunkte eines Sensors nennt AKUDIKO direkt, wenn der Satz seinen Namen oder einen Alias enthält und nach dem jetzigen Wert fragt. Heißt ein Sensor nur „Total power“, trägt man den Alltagsnamen als Alias ein:

| Sensor | Gesagt | Antwort |
|---|---|---|
| „Total power“ mit Alias „Ladeleistung Wallbox“ | „Aktuelle Ladeleistung der Wallbox“ | „Ladeleistung Wallbox: 7,4 Kilowatt.“ |
| „Auto Reichweite (mit Klima)“ | „Wie hoch ist die Reichweite vom Auto?“ | „Auto Reichweite (mit Klima): 143 Kilometer.“ |

Mindestens zwei Wörter des Namens müssen vorkommen oder der ganze Name. Passen zwei oder drei Sensoren gleich gut, nennt AKUDIKO alle. Nötig sind ein freigegebener Bereich und die Freigabe des Gerätetyps `sensor`; fehlt etwas davon, sagt AKUDIKO, was es ist.

**Bedeutung von An und Aus:** Bei manchen Helfern sagt „an“ nichts aus, z. B. bei einer Tablette, die noch genommen werden muss. In den AKUDIKO-Optionen **Bedeutung von An und Aus** die Entität wählen und beide Zustände beschreiben:

| Feld | Beispiel für „Tablette Anna“ |
|---|---|
| „An“ bedeutet | noch nicht genommen |
| „Aus“ bedeutet | genommen |
| Per Sprache als erledigt eintragen | Ja, „Aus“ heißt erledigt |

| Gesagt | Antwort |
|---|---|
| „Wurde die Tablette von Anna genommen?“ | „Tablette Anna: genommen, seit heute um 08:12 Uhr.“ |
| „Sind die Tabletten genommen?“ | Alle Helfer mit diesem Wort im Namen, auch in der Einzahl |
| „Anna hat die Tablette genommen“ | „Tablette Anna: genommen. Soll ich das eintragen?“; eingetragen wird erst nach „Ja“ |

Diese Sätze beantwortet AKUDIKO ohne Sprachmodell. Der Zeitpunkt kommt aus dem Verlauf von Home Assistant und stimmt auch nach einem Neustart; ist er dort nicht aufgezeichnet, fehlt er. Jeder an einem AKUDIKO kann fragen und eintragen. Bei Medikamenten im Zweifel immer selbst nachsehen: AKUDIKO weiß nur, was eingetragen wurde.

Template-Schalter und in andere Typen als Licht umgewandelte Schalter können beliebige Aktionen auslösen, auch in anderen Räumen. Nur freigeben, wenn ihre Wirkung bekannt ist.

Der Touchscreen sendet ausschließlich ein natives ESPHome-Geräteereignis, keine direkte service/action-Anfrage an climate.set_temperature. Die Zuordnung wird vom Event-Entity im HA-Register abgeleitet. Ist die Integration nicht eingerichtet, das Thermostat nicht freigegeben oder einem anderen Bereich zugeordnet, bleibt die Aktion gesperrt. Beim Einschalten gilt wieder die vorherige Betriebsart, nach einem HA-Neustart „heat“ oder die erste verfügbare. Thermostate ohne die Betriebsart „off“ lassen sich nicht ausschalten; ob im ausgeschalteten Zustand Frostschutz besteht, hängt vom Gerät ab. Nimmt das Thermostat eine Änderung nicht an, ertönt der Fehlerton und das Display nennt den Grund, siehe „Raumklima“ in Abschnitt 6. Der bisherige Sollwertbereich 5–30 °C und die Thermostatgrenzen gelten weiterhin.

## 4. Mistral / Sprachsteuerung: WICHTIG

Verwende einen eigenen AKUDIKO-Sprachassistenten bzw. eine dafür vorgesehene Assist-Pipeline. Aktiviere in der Mistral-Konversation unter den Home-Assistant-APIs **ausschließlich DODENA AKUDIKO – Raumsteuerung**. Deaktiviere „Device control“, „Home Assistant“, „ESPHome Device Builder“, Spook, Frigate und andere APIs mit Steuerzugriff. Deaktiviere die Option „Befehle bevorzugt lokal behandeln“ / „Prefer handling commands locally“, sofern sie angeboten wird. Weise diese Pipeline den AKUDIKOs zu. Nicht die Standard-Assist-Pipeline als Steuerungs-Fallback verwenden.

Die AKUDIKO-API erhält die Geräte-ID vom Home-Assistant-Sprachkontext; das Modell kann keinen anderen AKUDIKO als Ursprung angeben. Die Integration erlaubt nur registrierte, eindeutig zugeordnete AKUDIKOs, freigegebene Entitäten und direkte unterstützte Aktionen. Eigene private und gemeinsam genutzte Räume sind erlaubt; fremde Privatquartiere sind standardmäßig gesperrt. Eine administrativ erteilte, zeitlich begrenzte Autorisierung kann ausschließlich einzelne explizit freigegebene Entitäten eines fremden Privatbereichs freischalten. Erlaubte Funktionen: Zustand und Verlauf lesen, Termine lesen und nach Bestätigung eintragen, Licht/Schalter ein- und ausschalten, alle freigegebenen Lichter eines Raums schalten, einzelnen aktiven Celsius-Sollwert und Voreinstellung eines Thermostats einstellen, Thermostat ein- und ausschalten, Rollos, Medien und Ventilatoren steuern, einzeln freigegebene Szenen aktivieren, Listen führen, Option einer Auswahlliste wählen, Zahlenwert innerhalb seiner Grenzen setzen, Ansicht auf dem anfragenden AKUDIKO öffnen. Bei verweigerten Tool-Aufrufen wird die vorhandene lokale Fehlerton-Funktion des anfragenden AKUDIKOs direkt ausgelöst. Verbieten die Freigaben einen Befehl, soll die Modellantwort genau `AKUDIKO_DENIED` sein. Ist nur etwas unklar, fragt AKUDIKO nach, statt abzulehnen, z. B. „Meinst du die Stehlampe im Büro?“, und hört danach ohne Aktivierungswort wieder zu. Fehlen zu einer Frage die Daten, sagt AKUDIKO „Dazu habe ich keine Daten.“ Ergibt ein Satz keinen Sinn, antwortet das Modell mit `AKUDIKO_UNCLEAR`, und das Display zeigt NICHT VERSTANDEN. Allgemeine Wissensfragen können weiterhin vom Modell beantwortet werden.

Eigene Anweisungen im System-Prompt der Mistral-Konversation können das wieder einschränken. Sätze wie „lehne alles ab, was nicht eindeutig ist“ dort entfernen.

### Licht und Wecker ohne Sprachmodell

Die Integration stellt den Gesprächsagenten „AKUDIKO“ bereit. Er führt Sätze wie „Licht an“, „Licht aus“, „Mach das Licht in der Küche aus“, „Küchenlicht an“, „Stehlampe aus“ oder „Stelle Wecker 1 auf 20:25“ sofort selbst aus. Alles andere gibt er unverändert an das gewählte Sprachmodell weiter, ebenso alle Anfragen, die nicht von einem AKUDIKO kommen.

1. In den AKUDIKO-Optionen „Sprachassistent und Sprachmodell“ öffnen und das Sprachmodell wählen, z. B. Mistral.
2. Unter **Einstellungen → Sprachassistenten** beim Assistenten der AKUDIKOs als Konversationsagent „AKUDIKO“ wählen.

Die Einstellungen des Sprachmodells, insbesondere die ausschließlich aktive AKUDIKO-API, bleiben erforderlich. Es gelten dieselben Räume und Freigaben. Hat ein Raum gar kein Licht, sagt AKUDIKO das. Bei Sätzen über Licht („Licht“, „Lampe“, „heller“, „dunkler“) wird nur ein Schalter eingeschaltet, der als Licht eingetragen ist, auch nicht durch das Sprachmodell. Sonst zeigt das Display NICHT ALS LICHT.

**Lampen mit Namen:** „Stehlampe an“ oder „Schalte die Stehlampe im Büro aus“ schaltet genau diese Lampe. Es gelten Name und Aliasse aus Home Assistant; der Raum im Namen, z. B. „Stehlampe Wohnzimmer“, muss nicht mitgesprochen werden. Ohne Raumangabe zählt die Lampe im Raum des AKUDIKO, danach eine mit einem Namen, den es im Haus nur einmal gibt, z. B. „Leselampe“. Bei „Stehlampe“ oder „Deckenlampe“ in einem anderen Raum fragt AKUDIKO nach.

**Schalter, die Licht schalten:** Wandschalter und Steckdosen, hinter denen eine Lampe hängt, unter „Entitäten freigeben“ in dieses Feld eintragen. AKUDIKO behandelt sie dann in jedem Raum wie Lampen, auch bei „Licht an“ und „Licht aus“. Freigabe, Sperren und Raumgrenzen gelten weiter. Die Entität bleibt in Home Assistant ein Schalter; sie dort mit „Als anderen Gerätetyp anzeigen“ als Licht anzulegen, geht ebenfalls. Heizgeräte nie eintragen oder als Licht anlegen und in AKUDIKO sperren. Schalter, die smarten Lampen den Strom nehmen, ebenfalls nicht eintragen.

Lässt sich kein Licht des Raums schalten, zeigt der AKUDIKO ABGELEHNT mit dem Grund (Abschnitt 6). Die Entity-IDs stehen im Protokoll von Home Assistant.

**Zahlen** versteht AKUDIKO in allen festen Sätzen als Ziffern und als Wörter, z. B. „achtzehn Uhr dreißig“, „fünfzig Prozent“ oder „am sechsten Januar“.

**Wenn jemand weiterredet:** Folgt auf eine vollständige Frage oder einen Befehl nur noch ein Gespräch im Raum, zählt der erste Satz. Beginnt der nächste mit „Und“, „Nein“, einem Befehl oder ist er selbst eine Frage, zählt alles.

**Nur „Hey Akudiko“:** Dann sagt AKUDIKO „Ja?“ und hört weiter zu. „Abbrechen“, „Nein“ oder „Keinen“ beendet eine Rückfrage.

### Türen, Fenster und Bewegung

| Satz | Antwort |
|---|---|
| „Ist die Haustür auf?“, „Ist der Kühlschrank zu?“ | Ja oder Nein mit dem Zustand und seit wann |
| „Welche Türen sind offen?“, „Sind alle Fenster zu?“ | Namen aller offenen Türen oder Fenster |
| „Wann war die Haustür zuletzt auf?“ | Zeitpunkt des letzten Öffnens |
| „Wann war heute Bewegung im Flur?“ | Letzte Bewegung und wie oft es heute eine gab |

Es zählen freigegebene Binärsensoren mit der Geräteklasse Tür, Fenster, Öffnung, Garagentor, Bewegung, Belegung oder Präsenz, dazu Garagentore und Tore. Fehlt die Klasse, genügt ein Name, der mit „Tür“, „Fenster“, „Door“ oder „Window“ beginnt. Gerufen wird ein Sensor bei seinem Namen, einem Alias oder seinem Raum. Für „Bewegung“ nimmt AKUDIKO nie einen Türkontakt.

### Auto

„Wie voll ist das Auto?“, „Wie ist die Reichweite?“ und „Hat das Auto einen Fehler?“ beantwortet AKUDIKO aus der Integration des Autos, z. B. Nissan Connect, Renault oder Tesla. Die Sensoren dafür freigeben. Bei einer anderen Integration das Gerät oder einen Alias der Sensoren „Auto“ nennen. Ein eigener Name wie „Leaf“ gilt ebenfalls.

### Sprachprotokoll

In den AKUDIKO-Optionen „Sprachassistent und Sprachmodell“ lässt sich das **Sprachprotokoll** einschalten. Unter **Einstellungen → System → Protokolle** stehen dann Zeilen mit „Sprachprotokoll“: Raum, erkannter Satz, Antwort, Aktionen des Sprachmodells und der Grund einer Ablehnung.

Das Protokoll ist standardmäßig aus. Es enthält, was an den AKUDIKOs gesagt und geantwortet wird, auch Namen und Aufenthaltsorte. Nur zur Fehlersuche einschalten, die Bewohner informieren und Auszüge vor dem Weitergeben prüfen.

**Lichtgruppen** (auch Räume von Philips Hue) müssen unter „Freigegebene Einzelentitäten“ stehen; die Freigabe des Gerätetyps genügt nicht. Alle Lampen der Gruppe brauchen einen Bereich, den der AKUDIKO schalten darf, und dürfen nicht gesperrt sein. Die Gruppe selbst braucht ebenfalls einen Bereich.

### Helligkeit und Farbe

| Satz | Wirkung |
|---|---|
| „Licht auf 50 Prozent“, „Dimme das Licht auf 30 Prozent“ | Helligkeit aller freigegebenen Lampen im Raum; ausgeschaltete gehen dabei an |
| „Licht heller“, „Mach es dunkler“ | 20 Prozentpunkte mehr oder weniger, nur bei eingeschalteten Lampen und nie ganz aus |
| „Es ist zu dunkel hier“, „Zu hell“ | Heller oder dunkler; ausgeschaltetes Licht geht bei „zu dunkel“ an |
| „Licht rot“, „Mach das Licht warmweiß“ | Farbe oder Weißton |
| „Licht an, 3000 Kelvin, 100 Prozent“, „Licht auf 2700 Kelvin“ | Farbtemperatur als Zahl, auch zusammen mit der Helligkeit |
| „Licht in der Küche auf 20 Prozent“ | Lampen eines anderen erlaubten Raums |
| „Stehlampe auf 30 Prozent blau“ | Einzelne Lampe, über das Sprachmodell |

Farben: Rot, Orange, Gelb, Grün, Türkis, Cyan, Blau, Lila, Violett, Magenta, Pink, Rosa. Weißtöne: Warmweiß, Weiß, Neutralweiß, Tageslicht, Kaltweiß. Kann eine Lampe eine genannte Farbtemperatur nicht ganz erreichen, nimmt sie die nächste mögliche. Lampen, die etwas nicht können, bleiben dabei, wie sie sind; das gilt auch für Schalter, die als Licht eingetragen sind. Kann es keine Lampe im Raum, zeigt das Display NICHT DIMMBAR, KEINE FARBE oder AUSGESCHALTET.

### Wecker per Sprache

| Befehl | Wirkung |
|---|---|
| „Stelle Wecker 1 auf 20:25“ | Stellt die Zeit und schaltet den Wecker ein |
| „Stelle einen Wecker auf 7 Uhr“, „Weck mich um 7 Uhr“ | Verwendet den ersten ausgeschalteten Wecker und nennt ihn |
| „Wecker 1 an“, „Wecker 1 aus“ | Schaltet den Wecker ein oder aus |
| „Wecker aus“ | Schaltet den einzigen aktiven Wecker aus; bei mehreren fragt der AKUDIKO nach der Nummer |

Die Befehle gelten für die Wecker des gefragten AKUDIKOs. Die Wochentage bleiben, wie sie eingestellt sind. Klingelt der Wecker deshalb nicht innerhalb von 24 Stunden, nennt der AKUDIKO den Tag. Andere Formulierungen wie „halb acht“ versteht das Sprachmodell.

**Während der Wecker klingelt:** Der Ton kommt dreimal kurz hintereinander, danach sind etwa vier Sekunden Pause. In dieser Pause gilt das Aktivierungswort. Danach schweigt der Wecker, bis die Anfrage beendet ist, höchstens 30 Sekunden.

| Befehl | Wirkung |
|---|---|
| „Aus“, „Stopp“, „Wecker aus“, „Ich bin wach“ | Beendet das Klingeln; der Wecker bleibt für die eingestellten Tage aktiv |
| „Schlummern“, „Noch fünf Minuten“ | Klingelt nach fünf Minuten wieder |

Im Private Mode bleibt nur die Bedienung am Display.

### Erinnerungen per Sprache

| Satz | Wirkung |
|---|---|
| „Erinnere mich in 20 Minuten an die Pizza“ | Ansage nach Ablauf der Zeit |
| „Erinnere mich morgen um 8 Uhr daran, den Müll rauszubringen“ | Ansage zur Uhrzeit |
| „Sag mir in 5 Minuten Bescheid“ | Ansage ohne Anlass |
| „Sag mir Bescheid, wenn die Haustür aufgeht“ | Ansage, sobald das Gerät diesen Zustand meldet |
| „Erinnere mich an die Wäsche, wenn die Waschmaschine unter 5 Watt ist“ | Ansage, sobald der Wert eine Minute lang erreicht ist |
| „Sag mir Bescheid, wenn Lukas nach Hause kommt“ | Ansage bei der Ankunft |
| „Erinnere mich an das Paket, wenn ich nach Hause komme“ | Ansage, sobald du weg warst und wieder empfangen wirst |
| „Erinnere Lukas am 6. Januar um 10 Uhr an die Korrektur“ | Ansage bei einer anderen Person, deren Beacon AKUDIKO kennt |
| „Stelle einen Timer auf 40 Minuten“, „Timer 5 Minuten“ | Timer |
| „Ist ein Timer aktiv?“, „Wie lange läuft der Timer noch?“ | Restzeit und Uhrzeit aller eigenen Timer |
| „Lösche den Timer“, „Timer aus“, „Lösche alle Timer“ | Löschen; bei mehreren fragt AKUDIKO nach, welcher gemeint ist |
| „Welche Erinnerungen habe ich?“, „Lösche die Erinnerung an die Pizza“, „Lösche alle Erinnerungen“ | Vorlesen und Löschen der eigenen Erinnerungen |

Feste Zeiten versteht AKUDIKO ohne Sprachmodell, „wenn …“ braucht es. Fehlt der Anlass oder die Zeit, fragt er danach. Eine Erinnerung für jemand anderen löscht, wer sie gestellt hat, oder die Person selbst. Die Bestätigung nennt immer, worauf AKUDIKO wirklich wartet, z. B. „sobald Haustür auf Geöffnet wechselt“. Stimmt das nicht, die Erinnerung löschen und das Gerät genauer benennen.

- **Ort:** Die Ansage kommt an dem AKUDIKO, der deinen Beacon am stärksten empfängt. Bist du zu Hause, wirst aber nicht empfangen, spricht nach einer Minute der AKUDIKO, an dem du gefragt hast. Ohne erkannte Person gehört die Erinnerung zu diesem Gerät.
- **Unterwegs:** Die Ansage wartet bis zu 30 Tage, bis du wieder empfangen wirst, und nennt dann die ursprüngliche Zeit. Dafür braucht die Person einen Standort in Home Assistant, siehe Abschnitt 9.
- **Night Mode:** Erinnerungen, die du selbst verlangt hast, werden auch im Night Mode angesagt. Bei einem Alarm oder klingelnden Wecker folgen sie danach.
- **Einmalig:** Jede Erinnerung kommt genau einmal und übersteht einen Neustart von Home Assistant. Wiederholungen sind nicht möglich, dafür den Wecker oder den Kalender verwenden.
- **Freigaben:** Für „wenn …“ gelten dieselben Räume und Freigaben wie sonst. Zustände aus einem Privatquartier werden nur dort angesagt, persönliche Werte aus SOMA gar nicht. Den Text einer Erinnerung hört jeder im Raum.

### Nachrichten an andere

„Sag Anna, das Essen ist fertig“, „Richte Anna aus, dass wir losfahren“ oder „Sag Anna Bescheid, dass das Paket da ist“: Der AKUDIKO, der Annas Beacon am stärksten empfängt, liest ihr die Nachricht vor. Der Vorname genügt, ebenso „Captain“ und „Nummer 1“. Sätze wie „Sag Anna, sie soll essen kommen“ oder „Frag Anna, ob sie Hunger hat“ formuliert das Sprachmodell um.

| Lage | Verhalten |
|---|---|
| Anna wird empfangen | Die Nachricht wird sofort vorgelesen. Bei einer Anfrage, einem Anruf oder einem Alarm folgt sie danach |
| Night Mode an diesem AKUDIKO | Auf der Uhr steht nur „NACHRICHT VON“ mit dem Namen. Vorgelesen wird nach dem Ende des Night Modes |
| Anna ist nicht erreichbar | Die Nachricht wartet, bis ihr Beacon wieder empfangen wird |
| 24 Stunden nach dem Senden | Die Nachricht verfällt |

- Wer die Nachricht schickt, erkennt AKUDIKO am nächsten Beacon, nicht an der Stimme. Ist keiner in der Nähe, fehlt der Name.
- Nach mehr als fünf Minuten nennt die Ansage, wann die Nachricht gesendet wurde.
- Jeder im Raum hört die Nachricht. Bis zum Vorlesen liegt sie in Home Assistant, auch über einen Neustart hinweg, danach wird sie gelöscht.
- Eine bestimmte Uhrzeit oder Bedingung ist nicht möglich, und ein Handy bekommt keine Nachricht.

### Thermostat per Sprache

| Befehl | Wirkung |
|---|---|
| „Stelle das Thermostat auf 21 Grad“, „Heizung auf 21,5 Grad“ | Stellt den Sollwert |
| „Thermostat auf Eco“, „Heizung auf Komfort“ | Wählt eine Voreinstellung, die das Thermostat anbietet |
| „Thermostat, Modus Schlaf“, „Voreinstellung Schlaf“, „Heizung auf Schlafmodus“ | Dasselbe; „Schlafmodus“, „Nachtmodus“ und „Schlaf“ meinen dieselbe Voreinstellung |
| „Heizung an, Schlafmodus“ | Schaltet ein und wählt die Voreinstellung |
| „Welche Temperatur?“, „Wie warm ist es in der Küche?“ | Sagt die Temperatur des Raums: vom eingetragenen Temperaturfühler, sonst vom Thermostat oder vom einzigen Temperatursensor |
| „Thermostat aus“, „Schalte die Heizung ein“ | Schaltet das Thermostat |
| „Heizung im Büro auf 20 Grad“, „Heizung Büro aus“, „Büroheizung an“ | Dasselbe für einen genannten Raum |
| „Mir ist kalt“, „Es ist zu warm“, „Heizung zwei Grad höher“ | Ändert den Sollwert um ein Grad oder den genannten Wert und sagt den neuen an |

Diese Sätze führt der Gesprächsagent „AKUDIKO“ selbst aus, andere Formulierungen versteht das Sprachmodell. Gesetzt wird nur eine Voreinstellung, die auch genannt wurde; bietet das Thermostat sie nicht an, sagt AKUDIKO das. Gemeint ist das am AKUDIKO eingetragene Thermostat, sonst das einzige freigegebene des Raums. Geht etwas nicht, zeigt AKUDIKO ABGELEHNT mit dem Grund (Abschnitt 6).

Hat ein Raum kein Thermostat, schalten „Heizung an“ und „Heizung aus“ die freigegebene Steckdose, die nach einer Heizung benannt ist, z. B. „Steckdose Heizung“ oder „Heizlüfter“. Gibt es mehrere, nennt AKUDIKO ihre Namen. **Achtung:** Ein Heizgerät an der Steckdose läuft auch dann an, wenn niemand im Raum ist. Nur Geräte freigeben, die dafür geeignet sind.

### Rollos, Medien, Listen und Wetter per Sprache

| Satz | Wirkung |
|---|---|
| „Rollos runter“, „Rollo im Bad hoch“, „Rollos stopp“ | Alle freigegebenen Rollos des Raums |
| „Rollos auf 30 Prozent“ | Position; 100 Prozent ist offen |
| „Mach lauter“, „Leiser“ | Läuft auf diesem AKUDIKO das Radio (Abschnitt 22) oder im Raum Musik oder der Fernseher, ist dessen Lautstärke gemeint, sonst die Stimme von AKUDIKO |
| „Lautstärke auf 60 Prozent“ | Stimme von AKUDIKO, Werte wie bei „Lautsprecher“ in Home Assistant (Abschnitt 6) |
| „Mach den Fernseher aus“, „Pause“, „Schalte auf ARD“ | Freigegebenes Gerät, über das Sprachmodell |
| „Setz Milch auf die Einkaufsliste“, „Was steht auf der Einkaufsliste?“ | Freigegebene Liste, über das Sprachmodell. Ist keine freigegeben, bietet AKUDIKO sie auch nicht an |
| „Wie wird das Wetter morgen?“, „Brauche ich einen Schirm?“ | Antwort aus der Wetterquelle (Abschnitt 10), über das Sprachmodell |

### Erreichbarkeit und verhörte Namen

| Satz | Antwort |
|---|---|
| „Ist die Stehlampe erreichbar?“, „Ist die Stehlampe offline?“ | „Stehlampe ist erreichbar und aus.“ oder „Stehlampe ist nicht erreichbar.“ |
| „Welche Geräte sind nicht erreichbar?“, „Welche Lampen in der Küche sind offline?“ | Namen der Geräte, von denen kein Wert mehr kommt, höchstens sechs und die Anzahl der weiteren |

Die Antworten gelten für freigegebene Geräte. Ein Gerät mit mehreren Werten zählt erst als nicht erreichbar, wenn alle fehlen.

**Verhörte Namen:** Versteht die Spracherkennung den Namen eines Geräts falsch, z. B. „Steh Lampen Büro“ statt „Stehlampe Büro“, nimmt AKUDIKO das freigegebene Gerät mit dem ähnlichsten Namen. Im eigenen Raum und bei einem Namen, den es nur einmal im Haus gibt, genügt eine geringere Ähnlichkeit. Fragen beantwortet er mit dem richtigen Namen. Vor dem Schalten fragt er „Meinst du Stehlampe Büro?“ und schaltet erst nach „Ja“. Kommen zwei Geräte ähnlich gut in Frage oder ist die Nummer im Namen eine andere, rät er nicht.

### Räume, ganzes Haus und Anschlusssätze

**Fragen** gelten für das ganze Haus, z. B. „Sind noch Fenster offen?“. Fremde Privatquartiere bleiben ausgenommen. Das Sprachmodell erhält dafür die Zustände der freigegebenen Entitäten aller erlaubten Räume, höchstens 120 auf einmal.

**Befehle** gelten ohne Raumangabe nur für den Raum des gefragten AKUDIKOs. Das stellt die Integration sicher, auch wenn das Sprachmodell ein anderes Gerät wählt.

| Gesagt | Erreichbar |
|---|---|
| Kein Raum | Geräte des eigenen Raums |
| Name eines Geräts, das es nur einmal im Haus gibt, z. B. „Spülmaschine“ | Zusätzlich dieses Gerät |
| Ein Raum, z. B. „in der Küche“ oder „Küchenlicht“ | Geräte dieses Raums |
| „überall“, „im ganzen Haus“, „in allen Räumen“ | Alle erlaubten Räume |
| „im Obergeschoss“, „auf Deck 1“, „oben“, „unten“ | Räume dieser Etage. „Oben“ und „unten“ gelten vom AKUDIKO aus |
| „Und jetzt wieder aus“, „Mach es heller“ | Raum und Gerät des vorigen Satzes, eine Minute lang |

Licht, Thermostate, Temperaturen, Steckdosen und Schalter zählen nie als einmalig. Gibt es ein Gerät mehrfach, aber nicht im eigenen Raum, fragt AKUDIKO nach dem Raum. Räume werden an ihrem Namen oder Alias in Home Assistant erkannt, auch wenn sie leicht verhört sind („Wohnzimma“). Etagen brauchen in Home Assistant einen Namen und für „oben“ und „unten“ eine Ebene. Privatquartiere und nicht freigegebene Geräte bleiben gesperrt. Voraussetzung ist der Gesprächsagent „AKUDIKO“.

„Licht an“ schaltet alle freigegebenen Lichter, „Licht in der Küche aus“ die eines erlaubten anderen Raums. Lampen, die in Home Assistant als Schalter angelegt sind, gehören dazu, wenn sie als Licht eingetragen sind (siehe oben). Wird ein Befehl nur teilweise ausgeführt, ertönt der Fehlerton.

### Bestätigung mit einem Signalton

Ausgeführte Befehle bestätigt der AKUDIKO nur mit einem kurzen Ton. Fragen und Befehle mit einer zusätzlichen Frage werden gesprochen beantwortet. Das Modell antwortet dafür genau mit `AKUDIKO_OK`. Wurde nichts ausgeführt, gilt der Satz stattdessen als nicht verstanden. Enthält der System-Prompt des Konversationsagenten eine eigene Anweisung zur Bestätigung, z. B. „briefly confirm the action taken“, diese entfernen. AKUDIKOs mit älterer Firmware bestätigen weiterhin gesprochen.

### Ansichten per Sprache öffnen

„Hey Akudiko, zeige mir die Ortung“ oder „zeige mir die Temperatur“ öffnet die passende Ansicht auf dem AKUDIKO, der gefragt wurde. Möglich sind Uhr, Raumklima, Wecker, Ortung, Wetter, Warnungen, Mathemarch, Kalender, Kamera, Radio, Anker, Mikrofontest und Über, auch wenn eine Ansicht beim Wischen ausgeblendet ist. Eine Ansicht öffnet sich nur, wenn ausdrücklich etwas gezeigt oder geöffnet werden soll; „Wie spät ist es?“ oder „Wie warm ist es?“ wird gesprochen beantwortet, die Uhrzeit ohne Sprachmodell. Zusätzliche Sätze oder Automationen sind nicht nötig, solange die Pipeline die AKUDIKO-API verwendet. „Zeige mir die Haustür“ öffnet die Kamera mit diesem Namen (Abschnitt 19).

Fehlt nach „Zeige mir“ das Ziel, fragt AKUDIKO „Was soll ich zeigen?“. Kennt die Firmware eines AKUDIKO eine Ansicht noch nicht, sagt er, dass er dafür eine neuere Firmware braucht.

Auf „Welche Version ist installiert?“ öffnet sich die Ansicht Über, und AKUDIKO sagt die Versionen von Firmware und Integration.

Dieselbe Auswahl steht als Entität „AKUDIKO Bildschirm“ am AKUDIKO bereit, z. B. für eigene Automationen.

### Anfragen zur eigenen Person

„Zeige mir, wo ich bin“ öffnet die Ortung mit dem eigenen Beacon, „Wo bin ich?“ wird gesprochen beantwortet. Als eigener Beacon gilt der, der dem gefragten AKUDIKO am nächsten ist. Die Stimme wird nicht erkannt: Liegt ein fremder Beacon näher, wird dieser verwendet. Berücksichtigt werden nur Beacons und AKUDIKOs mit freigegebener Ortungsansicht (Abschnitt 9). Bei der gesprochenen Antwort erhält das Sprachmodell Name, Raum, Deck und die Angabe, ob der Raum unsicher ist.

### Fragen nach anderen Personen

„Wo ist Anna?“ wird gesprochen beantwortet, „Zeige mir, wo Anna ist“ öffnet die Ortung mit ihrem Beacon. Der Vorname genügt, solange er eindeutig ist. „Captain“, „Commander“ und „Nummer 1“ stehen für die Personen aus den Optionen „Captain und Nummer 1“, auch bei Anrufen. Welcher von mehreren Beacons zählt, beschreibt Abschnitt 9.

| Lage | Antwort |
|---|---|
| Beacon wird empfangen | Raum, bei unsicherer Ortung mit „vermutlich“ |
| Kein Empfang, Person ist in Home Assistant zuhause | zuhause |
| Kein Empfang, Person ist in einer Zone | Name der Zone |
| Kein Empfang, Person ist abwesend | unterwegs |
| Zustand der Person unbekannt | Standort nicht bekannt |

Auskunft gibt es nur an AKUDIKOs mit freigegebener Ortungsansicht und nur über Personen, deren Beacon für die Ortsanzeige freigegeben ist (Abschnitt 9). Das gilt auch für Zuhause und Zonen, die meist vom Handy stammen. Ohne zugeordnete Person gilt die Beacon-ID als Name. Name und Aufenthaltsort erhält dabei das Sprachmodell.

### Fragen nach früheren Werten

„Wie warm war es gestern im Bad?“, „Wann lief die Spülmaschine zuletzt?“ oder „Wie lange war das Fenster heute offen?“ beantwortet das Sprachmodell mit dem Verlauf aus Home Assistant. Es gelten dieselben Freigaben und Räume wie für aktuelle Werte.

- Home Assistant hebt Zustände standardmäßig zehn Tage auf (`purge_keep_days` des Recorders). Sensoren mit Langzeitstatistik reichen weiter zurück.
- Was der Recorder nicht aufzeichnet, ist nicht bekannt.
- Verbrauch und Kosten kommen aus dem Energiedashboard (Abschnitt 20).
- Eigene frühere Aufenthaltsorte und SOMA-Werte gibt es nur mit Autorisierungscode (Abschnitt 8), die anderer Personen nie. „Wo ist Anna?“ braucht keinen Code.

### Letzte Aktionen

Jeder AKUDIKO merkt sich für zwölf Stunden, was über ihn per Sprache geschaltet und was er gefragt wurde:

- „Was hast du als letztes geschaltet?“, „Was hast du zuletzt ausgeschaltet?“
- „Was hast du zuletzt alles geschaltet?“ nennt die letzten drei Befehle.
- „Was habe ich als letztes gefragt?“

Das steht nur im Arbeitsspeicher und ist nach einem Neustart von Home Assistant weg. Fragen nach persönlichen Werten und Geräte in fremden Privatquartieren werden nicht gemerkt.

**Berechtigungsgrenze:** Die Integration schützt den eigenen Steuerungsweg. Sie ersetzt nicht Home Assistants globale Zugriffskontrolle oder die Konfiguration anderer Assist-Pipelines und kann keine unabhängigen Aktionen/Automationen, direkten Dashboardzugriffe, fremde APIs oder absichtlich missbräuchlich programmierte Geräte überwachen. Die Registrierung und Freigabe darf nur von Admins gepflegt werden; ESPHome-Keys privat halten. Für die AKUDIKOs muss die exklusive API/Pipeline eingerichtet sein, bevor die Privatquartier-Sperre beansprucht wird. Die Rückmeldung hängt von der korrekten Übermittlung des Sprachkontexts durch den verwendeten Conversation Agent ab. Bei fehlender Geräte-ID wird der Steuerungszugriff verweigert. Eine zugewiesene private Kammer ohne AKUDIKO bleibt für alle anderen AKUDIKOs gesperrt.

## 5. Update

### Auf 0.7.18

1. **Integration:** in HACS aktualisieren, Home Assistant neu starten und Dashboards im Browser einmal neu laden.
2. **Firmware:** Die Firmware 0.7.17 gilt weiter. Wer eine ältere hat, installiert sie danach auf jedem AKUDIKO, in ESPHome mit **Install → Wirelessly** oder über das Update in Home Assistant. Beim ersten Bauen lädt ESPHome die Schrift Montserrat herunter.
3. **ANGIRA und ZIGARIA:** mindestens ANGIRA 0.3.0 und ZIGARIA (früher SCALOS) 0.4.0 installieren, damit diese Anker fast ohne Pause messen, auch iPhones, siehe Abschnitt 9.
4. **Ortung:** in den AKUDIKO-Optionen unter **Deckendämpfung für die Ortung** den Wert für das Haus eintragen, siehe Abschnitt 9. Vorgabe sind 8 dB. Wer Wände, Türen und Kamine einträgt, bekommt häufiger den richtigen Raum genannt; ohne sie rechnet die Ortung wie bisher.
5. **Haustürklingel:** Ein angelernter Klang und die bisherige Auswahl gelten weiter. Neu lässt sich je AKUDIKO ankreuzen, ob er Bild, leisen oder lauten Ton bringt. Was für die Ruhezeit angekreuzt ist, gilt jetzt auch im Night Mode. Sobald beide Teile aktualisiert sind, bekommen ihn auch die anderen AKUDIKOs und hören mit. Welche zuhören und melden sollen, steht in den AKUDIKO-Optionen unter **Haustürklingel: Zuhören und Melden**, siehe Abschnitt 18. Die Klingel **an einem AKUDIKO neu anlernen** lohnt sich: Erst dann vergleicht er auch Lautstärkeverlauf und Rhythmus. Nötig ist es nur, wenn sie vor 0.7.6 angelernt wurde.
6. **Lernen:** Damit AKUDIKO Vokabelfragen nach Fach und Buch beantwortet (Abschnitt 13), zuerst DODENA phase6 auf 0.1.6 und dann DODENA MATHEMARCH auf 1.0.2 aktualisieren.
7. **Vorrat:** Damit AKUDIKO leicht verhörte Artikel erkennt, bei ähnlichen nachfragt und den Lagerort beim Namen nennt, Home Inventory mindestens auf 0.1.17 aktualisieren.
8. **Aufräumen:** Der Schalter „AKUDIKO Klingel erkennen“ entfällt. Bleibt er in Home Assistant als „nicht mehr bereitgestellt“ stehen, dort löschen.

AKUDIKO hört nur noch nach eigenen Rückfragen ohne Aktivierungswort weiter zu (Abschnitt 6, „Rückfragen“). Der Schalter „AKUDIKO Unterhaltung“ entfällt.

Das Radio (Abschnitt 22) und die Zielerfassung (Abschnitt 21) gibt es erst, wenn beides aktualisiert ist. Ohne weitere Einstellung bietet das Radio die SWR-Sender in der Nähe an. Wer Radio bisher über „Lautsprecher“ gestartet hat, nimmt dafür jetzt den Player „Radio“.

Kommt das Update von einer Version vor 0.6.2, zuerst den folgenden Absatz beachten.

### Von einer Version vor 0.6.2

1. Zuerst die Integration aktualisieren und Home Assistant neu starten.
2. In jedem Geräteprofil den Abschnitt `packages:` ersetzen, siehe „Firmware von GitHub laden“ in Abschnitt 1. Name, Schlüssel und WLAN bleiben.
3. In ESPHome je Gerät **Install → Wirelessly** drücken.

Vom Ordner `akudiko/` im ESPHome-Konfigurationsordner werden danach nur noch die privaten Dateien aus Abschnitt 1 und eigene Töne gebraucht.

Das Energiedashboard ist danach abfragbar (Abschnitt 20). Wer das nicht möchte, schaltet es in den AKUDIKO-Optionen unter **Energiedashboard** aus.

### Künftige Updates

1. **Integration:** in HACS aktualisieren und Home Assistant neu starten. Dafür einmalig in HACS über das Menü oben rechts unter **Benutzerdefinierte Repositories** `https://github.com/grchb-82/akudiko` als Integration eintragen.
2. **Firmware:** in ESPHome **Install → Wirelessly** drücken oder das Update in Home Assistant starten.

**Update in Home Assistant:** Jeder AKUDIKO hat eine Entität „Firmware“. Sie vergleicht alle sechs Stunden die installierte Version mit der auf GitHub und installiert nur auf Knopfdruck. Dafür muss ESPHome als Add-on in Home Assistant laufen und das Geräteprofil enthalten; sonst fehlt der Knopf. Das Bauen dauert je nach Rechner viele Minuten, danach startet der AKUDIKO neu. Während ein Wecker klingelt oder ein Alarm aktiv ist, wird nicht installiert. Wer keine Abfragen bei GitHub möchte, deaktiviert die Entitäten.

### Von älteren Versionen

Beim Update von einer Version vor 0.6.1 außerdem:

- Weitere Kameras für die Ansicht „Kamera“ unter **Kameras** auswählen (Abschnitt 19). Die Kamera der Haustürklingel ist schon dabei. Wer sie auf einem AKUDIKO nicht zeigen will, wählt ihn dort ab.
- Die neuen Designs `LCARS VOY` und `LCARS LD` stehen im Menü des AKUDIKOs und in Home Assistant zur Auswahl (Abschnitt 6).

Beim Update von einer Version vor 0.6.0 außerdem:

- Neue Gerätetypen unter **Entitäten freigeben** auswählen, z. B. `cover` und `media_player`. Ohne Freigabe ändert sich nichts.
- Hat eine Person mehrere Beacons, zählt nur noch der zuletzt bewegte (Abschnitt 9). Der Gerätetracker eines liegenden Beacons meldet „Unbekannt“, sein Raum steht im Attribut `room`.
- Verstummt ein Beacon und meldet die App auf dem Handy „Zuhause“, bleibt sein letzter Raum stehen. Automationen, die nach drei Minuten „Abwesend“ erwarten, prüfen.

Beim Update von einer Version vor 0.5.0 außerdem:

Zuerst den Ordner `custom_components/dodena_akudiko/` kopieren und Home Assistant neu starten, danach `esphome/akudiko/` kopieren und alle AKUDIKOs flashen. Beim ersten Kompilieren lädt ESPHome die Schrift Inter herunter.

- Das Design bleibt LCARS, bis ein anderes gewählt wird (Abschnitt 6).
- Für die Haustürklingel die Kamera auswählen und den Klang anlernen (Abschnitt 18).

Beim Update von einer Version vor 0.4.0 außerdem:

Zuerst den Ordner `custom_components/dodena_akudiko/` kopieren und Home Assistant neu starten, danach `esphome/akudiko/` kopieren und **alle** AKUDIKOs flashen. Ein AKUDIKO mit älterer Firmware erkennt keine iPhones, seine übrigen Beacons funktionieren weiter. Ein iPhone lässt sich danach am AKUDIKO anlernen (Abschnitt 9).

Beim Update von einer Version vor 0.3.8 außerdem:

Zuerst den Ordner `custom_components/dodena_akudiko/` kopieren und Home Assistant neu starten, danach `esphome/akudiko/` kopieren und alle AKUDIKOs flashen. Damit die phase6-Vokabeln bei den Lernaufgaben erscheinen, DODENA MATHEMARCH auf 0.2.4 oder neuer aktualisieren.

- Die Lautstärke der Sprache steht nach dem Flashen auf jedem AKUDIKO einmalig auf 0 dB. Sie lässt sich danach wie gewohnt ändern (Abschnitt „Lautstärke der Sprache“).
- Automationen, die die Lautstärke des Lautsprechers setzen, anpassen: 80 % sind jetzt 0 dB, 5 % sind 3 dB.
- Für Anrufe beide AKUDIKOs flashen.

Beim Update von einer Version vor 0.3.5 außerdem:

Zuerst den Ordner `custom_components/dodena_akudiko/` kopieren und Home Assistant neu starten, danach `esphome/akudiko/` kopieren und die AKUDIKOs flashen. Eigene Töne und Modelle erneut darüberkopieren, falls sie dabei ersetzt wurden.

Schalter, hinter denen eine Lampe hängt, unter „Entitäten freigeben“ als **Schalter, die Licht schalten** eintragen (Abschnitt 4). Die Datei `akudiko/assets/stardate.h` wird nicht mehr gebraucht und kann gelöscht werden.

Beim Update von einer Version vor 0.3.4 außerdem beachten:

- Das Aktivierungswort ist nach dem Update auf jedem Gerät „Hey Akudiko“. „Computer“ oder beide lassen sich danach wieder auswählen (Abschnitt 6).
- Das Modell für „Hey Akudiko“ ist jetzt in der Firmware. Ein Modell in `/config/dodena_akudiko/` hat weiter Vorrang; wer das eingebaute verwenden will, löscht dort `hey_akudiko.json`, `okay_akudiko.json` und die zugehörige `.tflite`-Datei und startet die AKUDIKOs neu. Die Aufnahmen können bleiben.

Beim Update von einer Version vor 0.3.2 außerdem beachten:

- Das zweite Aktivierungswort heißt „Hey Akudiko“ statt „Okay Akudiko“. Ein Modell `okay_akudiko.json` aus 0.3.1 löschen, sonst hat es Vorrang vor dem eingebauten.
- Die Schwelle dafür heißt „Hey Akudiko Erkennungsschwelle“ und beginnt mit 50 %. Die alte Entität „Okay Akudiko Erkennungsschwelle“ kann in Home Assistant gelöscht werden.
- Eigene Aufnahmen mit „Okay Akudiko“ passen nicht zum neuen Wort. Sie lassen sich in den Optionen „Aktivierungswort Hey Akudiko“ löschen.

Beim Update von einer Version vor 0.3.1 außerdem:

**Kalender-Erinnerungen:** Termine aus den ausgewählten Kalendern werden 15 Minuten vorher angesagt, ganztägige am Vorabend. Bei Bedarf je Kalender ändern oder ausschalten (Abschnitt 16).

Beim Update von einer Version vor 0.3.0 außerdem:

1. Unter **Personen: Autorisierungscode, Privatquartier, Kalender** für Captain und Nummer 1 einen Code festlegen. Vorher geben SOMA und Zyxel keine Auskunft (Abschnitt 8).
2. Unter **Familienkalender** die Kalender auswählen (Abschnitt 16).
3. Helfer sperren, die niemand hören soll. Helfer mit Bereich sind lesbar, wenn ihr Gerätetyp freigegeben ist (Abschnitt 3).

Beim Update von einer Version vor 0.2.3 zuerst nur einen AKUDIKO flashen und Aktivierungswort, Sprachantwort, Anruf und Wecker ausprobieren, dann die übrigen.

Beim Update von einer Version vor 0.2.0 außerdem in den AKUDIKO-Optionen **Captain und Nummer 1** festlegen (Abschnitt 11). Vorher nimmt kein AKUDIKO den roten Alarm per Sprache an, und SOMA und Zyxel geben keine Auskunft (Abschnitt 15). Für Fragen nach dem Vorrat Home Inventory auf 0.1.16 oder neuer aktualisieren.

## 6. Display und Bedienung

Horizontal wischen wechselt zyklisch durch die eingeblendeten Ansichten. Die Anzeige verwendet zwei Rahmen: den Winkel mit farbigem Band oben, links und unten sowie den Doppelwinkel mit zwei Feldern für das Raumklima. Touchflächen verwenden dieselbe Geometrie wie die Darstellung.

| Ansicht | Anzeige und Bedienung |
|---|---|
| Uhr | Zeit, Datum, Wochentag, Profilname, nächster Wecker, Sekundenbalken; sind mehrere Wecker aktiv, zeigt das Feld unter WLAN z. B. 1/3 und wechselt beim Antippen zum nächsten, nach 30 Sekunden erscheint wieder der nächste fällige; sonst tippen für Assist, nach oben oder unten wischen wechselt die Uhr-Ansicht, siehe unten |
| Raumklima | Isttemperatur und Sollwert; Minus/Plus bei freigegebenem Thermostat; MODUS wählt die Voreinstellung; das Feld unten links zeigt AN oder AUS und schaltet das Thermostat |
| Wecker | Titel oben wechselt den Wecker; HIER/BLE wählt den Modus; TAGE wechselt das Tagesmuster; auf den Stunden oder Minuten nach oben oder unten wischen stellt sie, −5/+5 ändert die Zeit um fünf Minuten; Feld unten rechts schaltet AN/AUS |
| Ortung | Drehender 3D-Würfel mit allen Decks oder Deckliste, Karte und Zoom; siehe unten |
| Wetter | Aktuelles Wetter, die nächsten fünf Stunden und der nächste Tag; hoch oder runter wischen wechselt zu 24 Stunden und sechs Tagen, siehe Abschnitt 10 |
| Warnungen | Amtliche Warnungen der NINA-Integration; WEITER zeigt die nächste, siehe Abschnitt 12 |
| Mathemarch | Lernzeit heute, offene Aufgaben und nächste Klassenarbeit je Kind; WEITER zeigt das nächste, hoch oder runter wischen den Lernplan, siehe Abschnitt 13 |
| Kalender | Termine von heute und der nächsten sieben Tage, siehe Abschnitt 16 |
| Kamera | Livebild der freigegebenen Kameras, siehe Abschnitt 19 |
| Radio | Sender, Pegel und Lautstärke; hoch oder runter wischen wechselt den Sender, siehe Abschnitt 22 |
| Anker | Empfang der Beacons an diesem Gerät; anfangs ausgeblendet |
| Mikrofontest | Aufnahme und Wiedergabe zum Prüfen; anfangs ausgeblendet |
| Über | Firmwareversion und ESPHome-Version; MENÜ öffnet die Einstellungen |

Das linke blaue Feld zeigt die Verbindung. Es wird rot und nennt WLAN oder HA, wenn diese Verbindung fehlt.

Ereignisansichten: Startanimation, Sprachdialog, Autorisierung, roter und gelber Alarm, klingelnder Wecker, abgelehnte oder gescheiterte Anfrage (Hinweis und Fehlerton), Verbindung/System. Hausalarm hat Vorrang vor Wecker und Sprachdialog. Die Startanimation läuft bis zur Verbindung und einem vollständigen Durchlauf, jedoch mit einem Offline-Timeout. Die Verbindungsansicht erscheint kurz bei API-Verbindungsänderungen.

### Sprachdialog

Nach „Hey Akudiko“ oder einem Tippen auf die Uhr spielt AKUDIKO den Bereitschaftston. Mit dem Ende des Tons erscheint **ICH HÖRE ZU**, ab dann direkt sprechen. Das Mikrofon öffnet schon zur Hälfte des Tons, bei längeren Tönen 0,25 Sekunden vor dem Ende. Vorher steht MOMENT auf dem Display. Ohne Bereitschaftston (Lautstärke 0 %) bleibt das Mikrofon nach dem Aktivierungswort an.

| Hinweis | Bedeutung |
|---|---|
| ABGELEHNT | Der Befehl wurde nicht ausgeführt. Darunter steht der Grund, sofern er bekannt ist, z. B. NICHT FREIGEGEBEN; die Tabelle unter „Raumklima“ nennt die Abhilfe. Nach einem falschen Autorisierungscode steht dort nichts, der Grund aber im Sprachprotokoll (Abschnitt 8) |
| NICHT VERSTANDEN | Es wurde keine Sprache erkannt, oder der erkannte Satz ergibt keinen Sinn |
| SPRACHDIENST GESTÖRT | Spracherkennung, Sprachmodell, Sprachausgabe oder die Verbindung zu Home Assistant ist ausgefallen. Der Grund steht in den Protokollen von Home Assistant |

Hören zwei AKUDIKOs in verschiedenen Räumen dasselbe Aktivierungswort, antwortet nur der erste.

### Zwei AKUDIKOs in einem Raum

Beide Geräte in Home Assistant demselben Bereich zuweisen und in den AKUDIKO-Optionen hinzufügen. „Licht an“ gilt bei beiden für diesen Raum.

- **Der nähere antwortet:** Hören beide das Aktivierungswort, vergleichen sie, wie laut es war. Das Geräusch davor, z. B. ein Fernseher, und die Verstärkung des Mikrofons sind herausgerechnet. Nur einer spielt den Bereitschaftston und hört zu, der andere bleibt auf der Uhr.
- **Fast gleich laut:** Dann antwortet der AKUDIKO, der den nächsten Beacon am stärksten empfängt, ohne Beacon der schnellere.
- **Radio:** Spielt es auf einem der beiden, antwortet dieser, weil er es dafür stumm schaltet. „Radio aus“ und „Radio leiser“ gelten auch am anderen für das laufende Radio.
- **Bereitschaftston:** Er kommt bei zwei Geräten etwa 0,2 Sekunden später. Hört das zweite gerade nicht zu, z. B. im Private Mode, entfällt das Warten nach spätestens zehn Sekunden.
- **Nachsehen:** Das Sprachprotokoll nennt beide Werte in Dezibel. Der größere gewinnt ab einem Unterschied von 2 dB.
- **Amtliche Warnungen** liest nur einer der beiden vor.

Nötig ist auf beiden die Firmware ab 0.7.17. Den Schalter „AKUDIKO Zwei im Raum“ stellt die Integration selbst.

### Rückfragen

Fragt AKUDIKO selbst nach, z. B. „Welche Lampe meinst du?“ oder „Wohin möchtest du fahren?“, hört er danach ohne Aktivierungswort auf die Antwort. Nach jeder anderen Antwort ist wieder das Aktivierungswort nötig.

- **Beenden:** nichts sagen, auf das Display tippen oder „Danke“, „Stopp“ oder „Abbrechen“ sagen. Bei Stille schließt das Mikrofon ohne Ton und ohne Meldung.
- **Höchstens zwei Rückfragen** hintereinander öffnen das Mikrofon. Angebote wie „Kann ich noch etwas tun?“ zählen nicht.
- **Eigene Lautstärke:** „Lauter“ und „Leiser“ gelten für die Stimme von AKUDIKO nur nach dem Aktivierungswort, damit ein Gespräch im Raum sie nicht verstellt.

Solange das Mikrofon offen ist, geht der Ton wie nach dem Aktivierungswort an die Spracherkennung von Home Assistant.

### Ausgabe über einen anderen Lautsprecher

Jeder AKUDIKO kann einen Player aus Home Assistant nutzen, z. B. einen WLAN-Lautsprecher: in den AKUDIKO-Optionen den AKUDIKO bearbeiten und unter **Ausgabe über** den Player wählen.

| Auf dem anderen Lautsprecher | Immer am AKUDIKO |
|---|---|
| Antworten, Tagesbriefing, Radio | Signaltöne, Rückfragen, Wecker, Hausalarm, Haustürklingel, Anrufe, Erinnerungen und Nachrichten |

- Rückfragen bleiben am AKUDIKO, weil sich danach sofort das Mikrofon öffnet.
- Ist der Player nicht erreichbar, spricht und spielt der AKUDIKO selbst. Das gilt auch, wenn er einen Sender nicht annimmt oder nach etwa 30 Sekunden noch nichts spielt; auf der Seite „Radio“ steht dann kurz FEHLER neben seinem Namen.
- **AV-Receiver und andere DLNA-Geräte:** In Home Assistant die Integration „DLNA Digital Media Renderer“ einrichten und deren Player wählen. Solche Geräte können Sender mit `https` nicht abrufen, deshalb reicht Home Assistant sie als MP3 weiter. Dafür muss Home Assistant im eigenen Netz über `http` erreichbar sein, wie für die Sprachausgabe auch.
- Läuft dort Musik, wird sie für eine Antwort nur unterbrochen, wenn der Player Ansagen unterstützt. Sonst antwortet der AKUDIKO selbst.
- Die Lautstärke der Antworten ist die des Players. LAUTER und LEISER auf der Seite „Radio“ ändern sie, ebenso „Radio lauter“.
- Wer mit dem AKUDIKO spricht, macht das Radio dort leiser. Ein bis zwei Sekunden nach der Antwort ist es wieder so laut wie vorher. Das betrifft nur das Radio, das dieser AKUDIKO gestartet hat, keinen Film.
- Nach einem Neustart von Home Assistant kennt AKUDIKO das Radio dort nicht mehr, auch wenn es noch läuft. Dann noch einmal „Radio an“ sagen.

### Stimme mit Stimmung

Mit der Stimme `de_DE-thorsten_emotional-medium` von Piper wählt AKUDIKO die Stimmung selbst: schläfrig, wenn der vorgelesene Schlafwert unter 50 liegt, sonst neutral.

1. Piper in Home Assistant einrichten.
2. Unter **Einstellungen → Sprachassistenten** beim Assistenten der AKUDIKOs als Text-zu-Sprache **AKUDIKO** wählen, als Sprache Deutsch und als Stimme `thorsten_emotional`.

„AKUDIKO“ reicht jeden Text an Piper weiter. Gibt es mehrere Sprachausgaben, die gewünschte in den AKUDIKO-Optionen unter **Sprachassistent und Sprachmodell** wählen. Andere Stimmen funktionieren auch, dann ohne Stimmung.

### Raumklima

**MODUS** öffnet die Voreinstellungen des Thermostats, z. B. Eco oder Komfort, höchstens acht. Die aktive ist hervorgehoben. Ein Tippen wählt eine andere, ZURÜCK oder 20 Sekunden ohne Berührung schließen die Auswahl. Bietet das Thermostat keine Voreinstellungen an, fehlt das Feld.

Nimmt das Thermostat etwas nicht an, steht der Grund in Rot auf dem Display:

| Hinweis | Abhilfe |
|---|---|
| NICHT FREIGEGEBEN | Unter „Entitäten freigeben“ freigeben |
| EINZELN FREIGEBEN | Entität ohne eigenes Gerät einzeln freigeben (Abschnitt 3) |
| BEREICH FEHLT | Gerät in Home Assistant einem Bereich zuordnen |
| ANDERER BEREICH | Gerät dem Bereich des AKUDIKOs zuordnen |
| BEREICH PRÜFEN | Bereich der Entität und des Geräts sind verschieden |
| RAUM GESPERRT | Bereich unter „Raumfreigaben und Privatquartiere“ freigeben |
| AUSGESCHALTET | Zuerst einschalten |
| KEIN SOLLWERT | Betriebsart mit einem einzelnen Sollwert wählen |
| GRENZE ERREICHT | Möglich sind 5–30 °C innerhalb der Grenzen des Thermostats |
| KEINE BESTÄTIGUNG | Das Thermostat hat nicht innerhalb von 10 Sekunden geantwortet |

### Einstellungen am Gerät

In der Ansicht „Über“ öffnet **MENÜ** (unten links) die Einstellungen. **WEITER** (links) geht zum nächsten Eintrag, **FERTIG** führt zurück. Prozentwerte durch **Tippen oder Ziehen auf dem Balken** einstellen; sie gelten, sobald der Finger loslässt. **ÄNDERN** (unten links) erscheint nur bei den übrigen Einträgen. Ohne Berührung schließt sich das Menü nach 30 Sekunden.

| Eintrag | Bereich |
|---|---|
| Sprachausgabe | −27 bis +12 dB in Schritten von 3 dB |
| Wecker | 30–100 % |
| Helligkeit | 10–100 %, im Night Mode dessen eigene Helligkeit |
| Design | LCARS, Hell, Dunkel, LCARS VOY, LCARS LD, Vierkreis hell oder Vierkreis dunkel, siehe „Design“ |
| Aktivierungswort | „Hey Akudiko“ (Vorgabe), „Computer“ oder beide |
| Computer | Aussprache Deutsch, Englisch oder beide |
| Schwelle Computer, Schwelle Akudiko | 20–95 %, siehe „Aktivierungswort“ |
| Hey Akudiko | ÄNDERN öffnet das Anlernen, siehe Abschnitt 17 |
| Rauschfilter | Aus, Leicht oder Mittel, siehe „Tonfilter“ |
| Filtertest | ÄNDERN öffnet den Vergleich der Rauschfilter, siehe „Tonfilter“ |
| iPhone | ÄNDERN öffnet „iPhone anlernen“, siehe Abschnitt 9 |
| Klingel | ÄNDERN öffnet „Klingel anlernen“, siehe Abschnitt 18 |
| Radio | Alle Sender oder nur die eines Suchbegriffs, siehe Abschnitt 22 |
| Screens | ÄNDERN öffnet die Liste der Ansichten und schaltet dort jede ein oder aus |

Uhr und Über lassen sich nicht ausblenden. Die Auswahl gilt je Gerät und bleibt nach einem Neustart erhalten.

### Taste auf der Rückseite, Private Mode, Night Mode

| Bedienung | Wirkung |
|---|---|
| Einmal drücken | Private Mode an oder aus |
| Zweimal drücken | Night Mode an oder aus |
| 1 Sekunde halten | Display aus oder an |

Ein einzelner Druck wirkt nach etwa 0,4 Sekunden, weil der AKUDIKO auf einen zweiten wartet. Jeder Wechsel hat einen eigenen Ton, beim Display nur das Ausschalten.

Im **Private Mode** steht oben in Rot „PRIVAT“. Das Aktivierungswort ist aus und das Mikrofon stummgeschaltet, auch gegenüber Anforderungen aus Home Assistant und für den Mikrofontest. Nur ein Tippen auf den Uhrenbildschirm öffnet es für eine Anfrage, bis diese verstanden wurde; Rückfragen werden dort erneut per Tippen beantwortet. Uhr, Wecker, Durchsagen, Touch-Bedienung und Ortung laufen weiter. Der Schalter „Private Mode“ in Home Assistant schaltet ihn ebenfalls ein **und aus**; wer diesen Schalter bedienen darf, kann also auch das Mikrofon wieder freigeben. Die Sperre erfolgt in der Firmware und trennt das Mikrofon nicht elektrisch.

Der **Night Mode** zeigt alle Ansichten im LCARS-Aufbau in dunklem Rot auf Schwarz, auch den Hausalarm; welcher Alarm gilt, steht als Wort da. Die Helligkeit wird auf den Wert „Night Mode Helligkeit“ (Vorgabe 40 %) gesenkt und beim Ausschalten auf den vorherigen Wert zurückgesetzt. Bereitschafts-, Bestätigungs-, Fehler- und Tastentöne erklingen nur mit dem Anteil „Night Mode Tonlautstaerke“ (Vorgabe 10 %) ihrer üblichen Lautstärke; Wecker, Hausalarm, Warnton, Rufton und Sprachantworten bleiben gleich laut. Der Schalter „Night Mode“ eignet sich für Zeitpläne; er schaltet ein dunkles Display nicht ein, sein Ton erklingt aber auch dann.

Morgens endet der Night Mode von selbst:

| Raum | Ende |
|---|---|
| Mit Helligkeitssensor im Bereich des AKUDIKOs | Nach Sonnenaufgang, sobald es länger als 5 Minuten mindestens 300 lx hell ist. Der Wert steht in den Optionen „Night Mode bei Tageslicht beenden“; bei mehreren Sensoren zählt der hellste |
| Ohne oder bei ausgefallenem Sensor | Bei Sonnenaufgang |

Am Tag von Hand eingeschaltet, bleibt er an, bis es dunkel war und wieder hell wird.

Private Mode und Night Mode bleiben nach einem Neustart erhalten. Bei **dunklem Display** schaltet ein Antippen nur die Anzeige ein. Ein klingelnder Wecker und ein Hausalarm schalten sie ebenfalls ein. Nach einem Neustart ist sie an. Die Taste nicht gedrückt halten, während der AKUDIKO startet: Er wartet dann auf eine Übertragung per USB.

### Sprachanruf

„Rufe Lukas an“ oder „Lukas anrufen“ ruft eine Person, „Rufe im Büro an“ den AKUDIKO eines Raums. Für Personen muss ein Beacon mit Einwilligung registriert sein; gewählt wird der AKUDIKO, der ihn gerade am stärksten empfängt, sonst der, der ihn in den letzten 10 Minuten zuletzt empfangen hat. Andere Formulierungen wie „Ich möchte mit Lukas telefonieren“ versteht das Sprachmodell.

| Lage | Bedienung am Display |
|---|---|
| Du rufst an | ABBRECHEN |
| Es klingelt | JA nimmt an, NEIN lehnt ab |
| Verbunden | Zum Sprechen die große Fläche halten und bei „JETZT SPRECHEN“ reden; BEENDEN unten rechts |

- Ton wird erst nach der Annahme und nur bei gehaltener Fläche übertragen, auch im Private Mode.
- Die Sprache geht verschlüsselt (AES-GCM, neuer Schlüssel je Anruf) direkt von AKUDIKO zu AKUDIKO über UDP-Port 6060; Home Assistant erhält keinen Ton. Beide AKUDIKOs müssen sich im Netz direkt erreichen.
- Den Schlüssel überträgt Home Assistant über die ESPHome-API. Die API-Verschlüsselung im Geräteprofil muss aktiv bleiben.
- Ohne Antwort endet der Anruf nach 30 Sekunden, ein Gespräch nach 2 Minuten Stille. Ein Alarm beendet den Anruf.
- Bei einer kurzen Störung steht „SUCHE VERBINDUNG“ auf dem Display; erst nach 20 Sekunden ohne Empfang endet das Gespräch.
- Bricht ein Anruf ab, nennt der Sensor „AKUDIKO Anruf Diagnose“ auf beiden Geräten Grund, Dauer, Pakete und die längsten Pausen. „AKUDIKO Neustart Grund“ zeigt, ob das Gerät abgestürzt ist. Gesprochenes wird nicht aufgezeichnet.
- Im Anruf arbeitet das Mikrofon mit fester, geringerer Verstärkung (36 dB), damit nahe Stimmen nicht übersteuern. Leise Stimmen hebt der AKUDIKO danach an. Bei ausgeschalteter „Mikrofon Pegelautomatik“ gilt auch im Anruf der manuelle Wert.
- Rufton: Substitution `call_sound`, Lautstärke „Anrufton Lautstaerke“. Ein Anruf ist wie ein Alarm auch bei stumm geschaltetem Lautsprecher hörbar.

### Ortung

| Feld | Funktion |
|---|---|
| ZIEL 1/3 (unten links) oder Titel oben | Nächster freigegebener Beacon |
| Auf den Würfel tippen | Vergrößert den Teil des Hauses mit dem Ziel und allen Ankern, die es empfangen; noch einmal tippen oder ZURÜCK zeigt wieder das ganze Haus |
| Hoch / runter wischen | In Deckliste und Karte ein Deck höher oder tiefer |
| LISTE / 3D (links) | Wechsel zwischen Würfel und Deckliste; die Auswahl bleibt gespeichert |
| KARTE (unten rechts) | Grundriss des aktuellen Decks; dort öffnet Tippen auf den Grundriss den Zoom |
| ZURÜCK / KARTE (unten rechts) | Eine Ebene zurück |

Ist der Beacon einer Person zugeordnet, steht deren Name statt der Beacon-ID an der vermuteten Position. Jede Person erscheint nur einmal, auch mit mehreren Beacons (Abschnitt 9). Wird ein Beacon nicht empfangen, stehen unten sein letzter Raum und oben die Zeit seit dem Empfang, z. B. „ZULETZT KÜCHE“ und „VOR 12 MIN“. Ein gewähltes Deck bleibt stehen, bis erneut gewischt, der Beacon gewechselt oder die Ansicht verlassen wird. Unten steht dann, auf welchem Deck sich das Ziel befindet.

Das blaue Feld links zeigt, wie viele Anker den Beacon empfangen, z. B. 4/6. Gefüllte Sterne sind empfangende Anker, leere empfangen den Beacon gerade nicht. Ein Ziel mit weißem Punkt ist eine gemessene Position, ein leerer Ring nur eine Näherung. Nach zwei Minuten ohne Berührung kehrt die Anzeige zur Uhr zurück. Die Einrichtung beschreibt Abschnitt 9.

### Design

| Auswahl | Aussehen |
|---|---|
| `LCARS` | Farbiges Band oben, links und unten |
| `LCARS VOY` | Zwei Winkel, die sich oben treffen: Einer kommt von oben, einer von unten. In den bekannten warmen Farben |
| `LCARS LD` | Dieselbe Anordnung in Blau |
| `Reduktion hell`, `Reduktion dunkel` | Ohne Rahmen, in Grautönen und mit nur einer Signalfarbe |
| `Vierkreis hell`, `Vierkreis dunkel` | Schwarz, Weiß und Rot mit einem Ring am Rand, der einen Wert zeigt |

Die Auswahl steht am AKUDIKO unter **Über → MENÜ → DESIGN** und in Home Assistant als „AKUDIKO Design“. Sie gilt je AKUDIKO und bleibt nach einem Neustart erhalten. Eine Automation kann zum Beispiel abends auf „Reduktion dunkel“ wechseln. Der Night Mode zeichnet jedes Design in dunklem Rot auf Schwarz.

**LCARS VOY und LCARS LD:**

- Der Titel steht oben im Winkel. Tasten sind abgerundete Flächen am unteren Rand oder beschriftete Felder links.
- Was gerade gilt, ist hinterlegt: der laufende oder nächste Termin, die aktuelle Stunde, die nächste Aufgabe, das Deck. Überfällige Aufgaben sind rot.
- Das Wetter zeigt jetzt und die nächsten drei Stunden mit Regenstufe. Die zweite Taste führt eine Ansicht zurück.
- Beim Raumklima liegen Minus und Plus neben dem Sollwert, MODUS und AN/AUS links.

**Reduktion:** Orange zeigt, was gerade gilt, etwa den aktuellen Wert, den laufenden Termin oder die Sekunde. Eine runde Fläche neben einem Wort ist eine Taste, ein Wort ohne Fläche ist nur eine Angabe.

- Alle Tasten liegen an derselben Stelle wie bei `LCARS`.
- Roter und gelber Alarm füllen das ganze Display. Amtliche Warnungen ab „Mittel“ erscheinen auf gelbem Grund.
- Hoch- oder Runterwischen auf der Uhr wechselt hier zwischen Zeigern und großen Ziffern. Datum und Wecker stehen bei den Zeigern immer dort, wo sie nicht verdeckt werden.

**Vierkreis:** Der Ring zeigt auf jeder Hauptansicht etwas anderes.

| Ansicht | Ring | Bedienung |
|---|---|---|
| Uhr | Minuten, bei der Zeigeruhr Sekunden | Hoch- oder Runterwischen wechselt zwischen Ziffern und Zeigern |
| Raumklima | Skala von 5 bis 30 °C: rot die Temperatur, weißer Punkt der Sollwert | Minus und Plus, dazwischen die Voreinstellung, unten AN/AUS |
| Wecker | 24 Stunden: rot die Zeit bis zum Klingeln | Titel, Tage und Schalter antippen; auf Stunden oder Minuten wischen; HIER/BLE unten links |
| Wetter | 12 Stunden: rot, wann es regnet | Unten tippen oder wischen wechselt die Ansicht |
| Kalender | 12 Stunden: rot der laufende oder nächste Termin, weiß die folgenden | Unten tippen wechselt zu 7 Tagen, wischen blättert |
| Lernplan | Anteil der erledigten Lernzeit | Unten tippen wechselt das Kind, wischen blättert |
| Übrige Ansichten | Stelle der Ansicht in der Reihenfolge | Wie bei „Reduktion“ |

### Uhr-Ansichten

Diese Ansichten gehören zu den drei LCARS-Designs.

Nach oben oder unten wischen wechselt auf der Uhr zwischen vier Ansichten. Jeder AKUDIKO merkt sich seine Auswahl, auch nach einem Neustart.

| Ansicht | Ziffern | Nächster Wecker bei mehreren aktiven |
|---|---|---|
| Standard | Mit Wochentag, Datum und Wecker | Feld unter WLAN antippen |
| Schlanker Winkel | 1,6-mal so hoch | Weckzeit antippen |
| Volle Breite | Doppelt so hoch, eine Zeile | Weckzeit antippen |
| Stunden über Minuten | Doppelt so hoch und breiter, am weitesten lesbar | Weckzeit antippen |

**Akku:** Läuft der AKUDIKO ohne Netzteil, erscheint unten ein eigenes Feld mit vier Zellen und dem Ladestand in Prozent, in „Stunden über Minuten“ nur die Prozentzahl. Ab 20 % ist es rot. In den anderen Designs steht eine kleine Batterie beim Datum; in der Digitaluhr von Vierkreis zeigen die vier Kreise den Ladestand in Vierteln. Wann die Anzeige kommt und geht, steht unter „Akku“.

Der Profilname steht nur in der Standard-Ansicht von `LCARS`. Fehlt die Verbindung zu Home Assistant, wird ein sonst blaues Feld rot, und es erscheint OFFLINE.

### Lautstärke der Sprache

Der Regler gilt für Antworten, Durchsagen, Medien und Anrufe. 0 dB ist die Vorgabe und die lauteste Stufe ohne Verzerrung. Darüber verstärkt der AKUDIKO zusätzlich, das kann verzerren; diese Stufen sind auf dem Display rot. Im Anruf werden laute Spitzen vorher abgesenkt, sodass die Stimme lauter wird, ohne abgeschnitten zu werden.

| Display | „Lautsprecher“ in Home Assistant |
|---|---|
| +12 dB | 100 % |
| +6 dB | 90 % |
| 0 dB | 80 % |
| −6 dB | 70 % |
| −27 dB | 35 % |

Per Sprache geht beides: „Lautstärke auf 0 dB“, „Lautstärke auf minus 12 Dezibel“ oder „Lautstärke auf 50 Prozent“. Leiser als −27 dB wird AKUDIKO nicht und sagt das dazu. Das Sprachprotokoll nennt den eingestellten Wert.

### Lautstärke der Signaltöne

Jeder Ton hat in den Geräteeinstellungen einen eigenen Regler. Halber Wert klingt etwa halb so laut.

| Regler | Bereich | Vorgabe |
|---|---|---|
| Sprachbereitschaft Lautstaerke | 0–100 % | 20 % |
| Fehlerton Lautstaerke | 0–100 % | 25 % |
| Bestaetigungston Lautstaerke | 0–100 % | 25 % |
| Testton Lautstaerke | 0–100 % | 50 % |
| Begruessung Lautstaerke | 0–100 % | 60 % |
| Wecker Lautstaerke | 30–100 % | 80 % |
| Anrufton Lautstaerke | 0–100 % | 70 % |
| Warnton Lautstaerke | 0–100 % | 60 % |
| Klingelton Lautstaerke | 0–100 % | 70 % |
| AKUDIKO Gefecht Lautstaerke | 0–100 % | 35 % |
| Alarm Gelb Lautstaerke | 30–100 % | 100 % |
| Alarm Rot Lautstaerke | 50–100 % | 100 % |

Bei 0 % ist der Ton aus. Eine Stummschaltung unterdrückt Bereitschafts-, Bestätigungs-, Fehler- und Klingelton, nicht aber Wecker und Hausalarm.

### Begrüßung nach dem Einschalten

Wird ein AKUDIKO eingesteckt oder neu gestartet und ist ein Beacon höchstens etwa 2 m entfernt, begrüßt der AKUDIKO die Person mit Namen, z. B. „Guten Morgen, Anna.“ Mehrere Personen werden gemeinsam begrüßt. Der Captain wird mit „Captain“ und Nummer 1 mit „Commander“ statt mit dem Namen begrüßt.

| Uhrzeit | Begrüßung |
|---|---|
| 5–11 Uhr | Guten Morgen |
| 11–18 Uhr | Guten Tag |
| 18–23 Uhr | Guten Abend |
| 23–5 Uhr | Keine |

- Der Name stammt von der Person, der der Beacon zugeordnet ist (Abschnitt 9), sonst wird die Beacon-ID gesprochen.
- Es begrüßt nur der AKUDIKO, der dem Beacon am nächsten ist, einmal je Start und innerhalb der ersten Minute nach der Verbindung. Eine unterbrochene WLAN-Verbindung löst keine Begrüßung aus.
- Gesprochen wird mit der Stimme der Assist-Pipeline des AKUDIKO. „Begruessung Lautstaerke“ auf 0 % schaltet die Begrüßung für diesen AKUDIKO ab.
- Für eine passende Entfernung den Beacon kalibrieren (Abschnitt 9).

### Akku

„Akku Ladestand“ schätzt den Ladestand aus der Spannung. Am Netzteil ist die Spannung höher, der Wert zeigt dann meist 100 %. Verlässlich ist er etwa zehn Minuten nach dem Abziehen.

Das Gerät merkt nicht, ob ein Netzteil angeschlossen ist, und schließt es aus der Spannung. Die Uhr zeigt den Akku deshalb erst, wenn die Spannung unter 4,08 V gefallen ist. Beim Laden bleibt die Anzeige, bis der Akku fast voll ist, und der Wert ist etwas zu hoch.

### Aktivierungswort

Die Auswahl „Aktivierungswort“ legt fest, ob „Hey Akudiko“ (Vorgabe), „Computer“ oder beide gelten. Beide Modelle sind in der Firmware.

„Computer Modellsprache“ muss zur Aussprache passen:

| Auswahl | Erkennt |
|---|---|
| Deutsch | Deutsche Aussprache |
| Englisch (US) | Englische Aussprache |
| Deutsch + Englisch | Beide Aussprachen, mit etwas höherem Risiko für Fehlauslösungen |

Die „Mikrofon Pegelautomatik“ hält die Verstärkung zwischen 36 und 54 dB. Ein einzelnes lautes Geräusch verändert sie nicht. Bei wiederholter Übersteuerung sinkt sie um 6 dB und kehrt in ruhigen Phasen auf mindestens 48 dB zurück. Laufende Gespräche oder Fernsehton im Hintergrund verschlechtern die Erkennung deutlich; den AKUDIKO möglichst nicht neben Lautsprecher stellen. Die Empfindlichkeit lässt sich mit „Hey Akudiko Erkennungsschwelle“ und „Computer Erkennungsschwelle“ anpassen: niedriger bei ausbleibender Erkennung, höher bei Fehlauslösungen. Im ESPHome-Log steht bei jeder Erkennung, welches Modell angesprochen hat.

### Tonfilter

Ein **Hochpass** im Gerät entfernt Brummen und Trittschall unterhalb von etwa 90 Hz, bevor Aktivierungswort und Spracherkennung den Ton auswerten. Er ist immer aktiv.

Der **Rauschfilter** („Aus“, „Leicht“, „Mittel“) dämpft gleichmäßige Geräusche wie Lüfter oder Dunstabzug. Er läuft in Home Assistant und wirkt deshalb erst nach dem Aktivierungswort. Andere Stimmen oder den Fernseher entfernt er nicht. Viele Spracherkennungen kommen mit Rauschen selbst gut zurecht und verstehen gefilterten Ton schlechter, deshalb ist die Vorgabe „Aus“.

Der **Filtertest** zeigt, was in diesem Raum besser ist: Ansicht „Über“ → **MENÜ** → **FILTERTEST** → **ÄNDERN**.

1. Das Geräusch einschalten, das sonst stört, und **START** antippen.
2. Fünf Sätze sprechen, jeweils sobald das Feld mit dem Satz rot wird. Die Befehle werden nicht ausgeführt.
3. Das Display zeigt je Stufe, wie viele Sätze richtig erkannt wurden. Ist eine Stufe um mindestens zwei Sätze besser als die eingestellte, übernimmt **ÄNDERN** sie. Weniger kann Zufall sein; **NEU** wiederholt den Test.
4. Zum **Anhören** AUS, LEICHT oder MITTEL antippen: Das Gerät spielt den ersten Satz so, wie ihn die Spracherkennung mit dieser Stufe bekommen hat. Eine andere Stufe spielt denselben Satz zum Vergleich, dieselbe Stufe noch einmal den nächsten. Leise Aufnahmen werden dafür lauter wiedergegeben.

Jeder Satz geht dreimal an die Spracherkennung des Assistenten, der für das Gerät eingestellt ist, bei einem Clouddienst also 15 Anfragen je Durchgang. Die Aufnahmen liegen nur im Arbeitsspeicher von Home Assistant, bis die Seite verlassen wird, höchstens 15 Minuten; danach ist kein Anhören mehr möglich (NICHT GELADEN). Mit eingeschaltetem Sprachprotokoll steht im Protokoll von Home Assistant, was bei jeder Stufe verstanden wurde.

## 7. Wecker

Drei lokale Zeitpläne pro AKUDIKO sind in den Geräteeinstellungen und auf dem Weckerbildschirm verfügbar. Zeitwert ist die Minute des Tages (390 = 06:30). Tagesmaske: Montag = 1, Dienstag = 2, Mittwoch = 4, Donnerstag = 8, Freitag = 16, Samstag = 32, Sonntag = 64. 0 bedeutet einmalig, 31 Mo–Fr, 96 Wochenende, 127 täglich. Die Touch-Auswahl schaltet zwischen diesen vier Mustern; individuelle Kombinationen sind unter den HA-Entitäten einstellbar. Nach einmaligem Auslösen wird der betreffende Plan deaktiviert. Eine geänderte Weckzeit gilt auch am selben Tag, wenn der Plan heute schon geklingelt hat.

Der Alarm beginnt mit der Hälfte der eingestellten „Wecker Lautstaerke“ und erreicht nach 30 Sekunden den vollen Wert; STOP beendet ihn und „5 min“ aktiviert Schlummern. Nach fünf Minuten ununterbrochenem Klingeln endet er automatisch. Er klingelt auch bei stummgeschaltetem oder leise gestelltem Lautsprecher; danach gelten dessen Einstellungen wieder.

Jeder Plan kann AKUDIKO oder Beacon verwenden. Bei Beacon-Modus muss die Entität „AKUDIKO Wecker Beacon-ID“ den passenden zentral registrierten Beacon enthalten. Wenn die Integration keine ausreichend plausible frische Position erhält, der nächste AKUDIKO nicht ausdrücklich erlaubt oder nicht erreichbar ist oder keine Startbestätigung kommt, klingelt nach etwa fünf Sekunden der ursprüngliche AKUDIKO. Bei unklarer Netzwerklage können beide AKUDIKOs klingeln; es ist keine garantierte akustische Empfangsbestätigung. Keine Router- oder Internetausfälle können durch einen Beacon behoben werden. Ohne gültige Uhrzeit (insbesondere nach Stromverlust ohne HA-Zeitsynchronisation) kann ein lokaler Wecker nicht zuverlässig auslösen.

## 8. Privatquartiere und Autorisierung

### Autorisierungscode per Sprache

| Mit Code | Ohne Code |
|---|---|
| SOMA (Captain), Zyxel (Captain und Nummer 1) | Alle übrigen DODENA-Integrationen |
| Eigene frühere Aufenthaltsorte | „Wo ist Lukas?“ |
| Werte aus dem eigenen Privatquartier, von außerhalb gefragt | Im eigenen Privatquartier |
| Persönliche Kalender | Familienkalender |
| | Roter Alarm |

Einrichten in den Optionen **Personen: Autorisierungscode, Privatquartier, Kalender**. Der Beacon muss über seinen Gerätetracker einer Person zugeordnet sein (Abschnitt 9). Der Code besteht aus drei Wörtern des Buchstabieralphabets und drei Ziffern. Jede Person bekommt einen eigenen und erreicht damit nur ihre eigenen Daten.

Gesprochen wird erst der Vorname, dann der Code; „Autorisierung“ davor ist möglich. Fragt AKUDIKO „Autorisierung erforderlich.“, hört er gleich wieder zu und beantwortet nach dem Code die ursprüngliche Frage. Der Code lässt sich auch vorab nennen.

Nach dieser Aufforderung gilt jeder Satz an diesem AKUDIKO als Versuch, auch ein falsch verstandener: bis zu eine Minute lang, nach einem falschen Code noch 30 Sekunden. So gelangt kein Teil des Codes ins Sprachprotokoll oder zum Sprachmodell. „Abbrechen“ beendet das Warten. Wird nur die vorige Frage wortgleich wiederholt, zählt das nicht als Versuch, und AKUDIKO fragt erneut nach dem Code.

- Er gilt nur zusammen mit dem Beacon der Person als nächstem Beacon, nur an diesem AKUDIKO und fünf Minuten lang. Verschwindet der Beacon, endet die Autorisierung früher.
- Nach fünf falschen Codes ist die Eingabe zwei Minuten gesperrt. AKUDIKO sagt nie, was falsch war. Das eingeschaltete Sprachprotokoll (Abschnitt 4) nennt den Grund, z. B. dass der Vorname nicht zum nächsten Beacon gehört, aber nie etwas vom Gesagten.
- Schreibt die Spracherkennung Buchstabierwörter zusammen, z. B. „Alphabravo Charlie“, erkennt AKUDIKO sie trotzdem, wenn sie eindeutig sind.
- Der Code steht am Ende des Satzes, die drei Ziffern werden einzeln gesprochen. „Hundertdreiundzwanzig“ oder ein „bitte“ danach machen ihn ungültig.
- Mit Code lässt sich im Privatquartier nur lesen, nicht schalten.
- Gespeichert wird nur ein Prüfwert. Sprachprotokoll und Sprachmodell erhalten den Code nicht.

**Grenzen:** Wer im Raum ist, hört Code und Antwort. Eine Spracherkennung in der Cloud, z. B. von Mistral, erhält den gesprochenen Code ebenfalls, und die Fehlersuche des Sprachassistenten in Home Assistant zeigt Administratoren die letzten erkannten Sätze. Der Code schützt vor Neugier im Haushalt, nicht vor einem Angreifer. Keinen Code verwenden, der auch anderswo gilt.

### Temporäre Autorisierung durch Administratoren

Die ursprüngliche Raumgrenze bleibt wirksam. In HA **Entwicklerwerkzeuge → Aktionen** stehen drei Admin-Aktionen zur Verfügung:

- `dodena_akudiko.issue_authorization`: Ursprungspod, fremden Privatbereich und Dauer (1–15 Minuten) wählen. Die Antwort enthält sechs zufällig erzeugte Buchstabierwörter/Ziffern (zum Beispiel „ALPHA BRAVO FOXTROTT 8 9 CHARLIE“). Der Einmalcode gilt 120 Sekunden.
- `dodena_akudiko.redeem_authorization`: denselben AKUDIKO, Bereich und Code im lokalen, authentifizierten Administratordialog eingeben. Nur einzeln freigegebene Entitäten werden freigeschaltet; Sperren, Regeln für Gruppen, lokale Touchsteuerung und zulässige Gerätetypen bleiben wirksam.
- `dodena_akudiko.revoke_authorization`: Freigabe und offenen Code sofort für AKUDIKO/Bereich widerrufen.

Nach fünf Fehlversuchen pro AKUDIKO innerhalb von zwei Minuten wird die Eingabe gesperrt. Codes werden innerhalb der Integration nur als HMAC gespeichert. Diese Einmalcodes werden nicht gesprochen. HA-eigene Aufrufprotokolle/Traces können Aktionsdaten enthalten; nur den Admin-Dialog verwenden und Codes nicht unnötig historisieren. Neustart oder Optionsänderung löscht offene Codes und Freigaben.

## 9. Beacon, Ortung und Raspberry Pi als weiterer Anker

Beacons werden ausschließlich in der Integration angelegt. In ESPHome ist keine Einstellung nötig: Die Integration überträgt die Registrierungen an alle AKUDIKOs, auch nach einem AKUDIKO-Neustart. Die AKUDIKOs messen dann automatisch.

1. **Beacon registrieren:** In den Integrationsoptionen „Beacon registrieren / widerrufen“ eine Beacon-ID (Kleinbuchstaben, Zahlen, Bindestrich/Unterstrich), zuständigen AKUDIKO (nur dessen Beacon-Wecker folgt diesem Beacon), erlaubte AKUDIKOs als Alarmziel und ausdrückliche Einwilligung angeben. „Neuen Beacon mit MAC registrieren“ eignet sich für Sender mit fester BLE-MAC. „Neuen iBeacon registrieren“ verwendet stattdessen UUID, Major und Minor und funktioniert auch bei wechselnder MAC, z. B. mit dem BLE-Sender der Home-Assistant-App für Android. Bis zu zehn Beacons sind möglich. Zum Bearbeiten den vorhandenen Beacon auswählen; ohne Einwilligung wird er entfernt.
2. **Anker vermessen:** Unter „AKUDIKO hinzufügen oder bearbeiten“ für jeden AKUDIKO X/Y/Z in Metern eintragen und „Anker vermessen“ aktivieren.
3. **Beacon kalibrieren:** Beacon mit freier Sicht 1 m vor einen AKUDIKO legen, mindestens eine Minute warten und „Beacon in 1 m Abstand kalibrieren“ ausführen. Der gemessene Pegel wird als Referenz übernommen. Referenz und Pfadverlustexponent lassen sich im Beacon-Dialog auch von Hand eintragen.

Ein Beacon wird nur empfangen, solange er sendet. Viele Uhren und Kopfhörer senden nicht, während sie mit dem Handy verbunden sind; die Ortung zeigt dann den letzten Raum oder „KEIN EMPFANG“.

**Beacon der Home-Assistant-App (Android) wird nicht erkannt:** Häufig ist in der App die niedrigste Sendeleistung („Ultra Low“) eingestellt, die nur sehr kurze Entfernungen überbrückt.

1. In der App unter **Einstellungen → Companion App → Sensoren verwalten → BLE Transmitter** die Übertragung einschalten und die Sendeleistung auf „Medium“ oder „High“ stellen. „High“ belastet den Akku stärker. Ist die Übertragung auf bestimmte WLANs beschränkt, muss das eigene dabei sein.
2. Die Kennung des Sensors hat die Form `UUID-Major-Minor`. Im Beacon-Dialog die drei Teile getrennt eintragen.
3. Der App in Android die uneingeschränkte Akkunutzung erlauben.
4. Handy neben den AKUDIKO legen und eine Minute warten. „AKUDIKO Anker Status“ am AKUDIKO nennt dann die Beacon-ID.
5. Danach neu kalibrieren, weil sich der Pegel mit der Sendeleistung ändert.

Die Entität „AKUDIKO Anker Status“ nennt den jeweils nächsten fehlenden Schritt:

| Status | Bedeutung |
|---|---|
| Kein Beacon | Kein Beacon mit Einwilligung registriert |
| Nicht vermessen | Für diesen AKUDIKO fehlen die Koordinaten |
| Beacon offen | Beacon noch nicht kalibriert |
| Kalibriert | Anker vermessen und Beacon kalibriert, unabhängig vom aktuellen Empfang |

Jeder AKUDIKO misst alle 10 Sekunden für fünf Sekunden, im Akkubetrieb zum Stromsparen nur alle 30 Sekunden, außer bei geöffneter Ortungsansicht, kurz nach dem Start und bei Alarm. Das Gerät erkennt den Akkubetrieb an der Spannung des Akkus, beim Laden eines leeren Akkus gilt er daher noch eine Weile. Bei Sprach- oder Alarmaktivität und während das Radio läuft, wird die Messung unterbrochen; der Schalter „AKUDIKO Anker Messung“ schaltet sie ganz ab. Nicht registrierte BLE-Geräte werden weder gespeichert noch gemeldet. Nur aktuelle Messwerte werden zentral verarbeitet.

Home Assistant zeichnet die Messwerte aller Anker auf. Wer sie dort nicht braucht, hält die Datenbank mit diesem Eintrag in der `configuration.yaml` klein:

```yaml
recorder:
  exclude:
    entity_globs:
      - sensor.*anker_messwerte*
      - text.*beacon_liste*
```

**Weitere ESPHome-Geräte als Anker:** Ein Anker mit [DODENA ANGIRA](https://github.com/grchb-82/angira) und die Waage [DODENA ZIGARIA](https://github.com/grchb-82/scalos), früher SCALOS, messen Beacons wie ein AKUDIKO. Das Gerät in Home Assistant hinzufügen, dann in AKUDIKO „Weiterer Anker (z. B. Waage)“ öffnen, das Gerät wählen und Bereich, Deck und bei Bedarf die gemessenen X/Y/Z-Koordinaten eintragen. Ein Bereich darf mehrere solche Anker und zusätzlich einen AKUDIKO enthalten. Der Anker erhält die Liste der registrierten Beacons und meldet nur deren Signalstärke. Er nimmt keine Sprachbefehle, Alarme oder Begrüßungen an. „Aktiv“ ausschalten entfernt ihn und löscht die Liste auf dem Gerät. Weicht die Entfernung am neuen Anker deutlich ab, die RSSI-Korrektur eintragen, siehe „Ein Gerät zeigt falsche Entfernungen“.

Für den **Raspberry Pi mit HAOS**: In HA Bluetooth aktivieren, dann in AKUDIKO „Raspberry Pi Anker“ den lokalen Adapter anhand seiner Bluetooth-Quelle auswählen, Bereich und gemessene X/Y/Z-Koordinaten eintragen. Das verwendet HA's per-Quell-Advertisement-API, keine zusätzliche ESPHome-Firmware auf dem Pi. Der Pi kann mehrere registrierte Beacon-Adressen sehen. Falls Adapter oder Quelle nicht verfügbar sind, gibt es keine Pi-Messwerte. Alle Anker benötigen Koordinaten im selben Bezugsrahmen in Metern.

Distanzanzeige nur bei kalibriertem Beacon; RSSI-Distanz ist eine Näherung. Für einen Beacon-Wecker werden mindestens vier räumlich nicht koplanare Anker, ausreichend frische zeitlich zusammenhängende Messwerte und eine widerspruchsarme Lösung gefordert. Bei mehrdeutiger Zuordnung oder einem nicht erlaubten nächstgelegenen AKUDIKO wird lokal geweckt. Keine Positionierungshistorie, keine Personenerkennung ohne Einwilligung.

### Ein Gerät zeigt falsche Entfernungen

Zuerst prüfen, woran es liegt:

- **Ein Beacon liegt an allen Geräten daneben:** Diesen Beacon neu kalibrieren, mit „Beacon in 1 m Abstand kalibrieren“.
- **Ein Gerät liegt bei allen Beacons daneben:** Für dieses Gerät eine RSSI-Korrektur eintragen, wie folgt.

Die Kalibrierung gehört zum Beacon und gilt für alle Anker. Sie deshalb nie an dem Gerät ausführen, das falsch misst: Dort würde die Entfernung danach stimmen, an allen anderen nicht mehr.

1. **Standort prüfen:** Metall, ein Heizkörper oder ein Netzteil direkt am Gerät schwächt den Empfang. Sind mehr als etwa 10 dB nötig, hilft Umstellen meist mehr als eine Korrektur.
2. **Beacon kalibrieren**, und zwar an einem AKUDIKO, der gut misst.
3. **Messen:** Denselben Beacon mit freier Sicht 1 m vor das betroffene Gerät legen, eine Minute warten und die Entfernung auf dem Bildschirm „Anker“ ablesen. Fehlt er, am AKUDIKO in den Einstellungen unter **Screens** einschalten.
4. **Eintragen:** In den AKUDIKO-Optionen unter **Anker als Liste** bei diesem Gerät die RSSI-Korrektur eintragen. Steht dort schon ein Wert, den neuen dazuzählen.

| Anzeige bei 1 m Abstand | Korrektur |
|---|---|
| 0,5 m | −6 dB |
| 2 m | +6 dB |
| 3 m | +9,5 dB |
| 5 m | +14 dB |
| 10 m | +20 dB |

Die Tabelle gilt für den Pfadverlustexponenten 2, die Vorgabe im Beacon-Dialog. Ein positiver Wert holt den Beacon näher heran.

**ANGIRA und ZIGARIA** zeigen keine Entfernung an. Dort den Pegel in Home Assistant an der Entität „AKUDIKO Anker Messwerte“ des Geräts ablesen, z. B. `-72` in `15|a3f1=-72`. Stehen dort mehrere Beacons, gehört der Wert, der am nächsten bei 0 liegt, zum Beacon vor dem Gerät. Korrektur = „RSSI bei 1 m“ aus dem Beacon-Dialog minus dieser Pegel, z. B. −60 − (−72) = +12 dB. Diesen Wert statt eines vorhandenen eintragen, nicht dazuzählen. Die Rechnung gilt für jeden Exponenten.

### iPhone anlernen

Ein iPhone wechselt seine Bluetooth-Adresse alle paar Minuten. Nach einer einmaligen Kopplung erkennt AKUDIKO es trotzdem, ohne App und ohne Beacon in der Tasche. Es genügt, ein iPhone an **einem** AKUDIKO anzulernen; alle anderen erhalten den Schlüssel von Home Assistant.

1. Am AKUDIKO in der Ansicht „Über“ **MENÜ** antippen, mit **WEITER** bis **IPHONE ANLERNEN** gehen und **ÄNDERN** antippen.
2. Wem gehört das iPhone? Durch Antippen die Person wählen, dann **START**.
3. Am iPhone **Einstellungen → Bluetooth** öffnen und unter „Andere Geräte“ den Namen antippen, den der AKUDIKO anzeigt, z. B. „AKUDIKO 7F3A“. Der Name ist jedes Mal ein anderer, weil iOS bekannte Namen ausblendet. Dafür sind zwei Minuten Zeit.
4. Am iPhone auf **Koppeln** tippen. Das iPhone ist danach als Beacon registriert, und in Home Assistant erscheint eine Benachrichtigung.
5. Zwei Fragen am AKUDIKO beantworten:
   - **ORT ZEIGEN?** JA zeigt den Ort des iPhones auf den AKUDIKOs mit Ortungsansicht.
   - **RAUM IN HA?** JA legt in Home Assistant das Gerät „Beacon …“ mit dem Raum als Zustand an. Home Assistant zeichnet den Verlauf auf. Das Gerät danach unter **Einstellungen → Personen** zuordnen.

Danach kann der Eintrag „AKUDIKO …“ auf dem iPhone mit „Dieses Gerät ignorieren“ gelöscht werden; die Ortung funktioniert weiter. Das iPhone wird nur bei eingeschaltetem Bluetooth empfangen.

**Gesperrte iPhones:** Viele iPhones senden kaum noch oder gar nicht mehr, sobald sie gesperrt sind; das hängt von Gerät und iOS-Version ab und lässt sich vom AKUDIKO nicht ändern. Die Ortung zeigt dann den letzten Raum mit der Zeit seit dem Empfang. Einen Raumwechsel in der Tasche bemerkt sie erst, wenn das iPhone wieder sendet. Zuverlässiger ist ein kleiner Beacon am Schlüsselbund.

Nach einem Gerätewechsel oder wenn das iPhone gelöscht wurde, neu anlernen.

Der neue Beacon heißt nach der Person, z. B. `anna-iphone`, und gehört ihr auch ohne Gerätetracker. Beide Antworten lassen sich im Beacon-Dialog ändern, dort stehen auch Kalibrierung und Wecker-Ziele. Wird die Seite ohne Antwort verlassen, bleibt der Gerätetracker aus, und die Anzeige des Orts richtet sich nach den bisherigen Beacons der Person. Wird die Einwilligung entfernt, löscht das den Schlüssel in Home Assistant und auf allen AKUDIKOs und Ankern.

| Anzeige | Bedeutung |
|---|---|
| ERST CODE SAGEN | Die Person hat einen Autorisierungscode. Code am AKUDIKO sagen (Abschnitt 8) und die Seite neu öffnen |
| BEACON FEHLT HIER | Wie oben, aber der bisherige Beacon der Person ist nicht hier |
| RANG IN HA ERGÄNZEN | Captain oder Nummer 1 wurde nicht übernommen, weil niemand autorisiert war. Das iPhone in den Optionen unter **Captain und Nummer 1** ergänzen, sonst gilt sein Besitzer neben dem iPhone nicht mehr als berechtigt |
| NICHT GEKOPPELT | Am iPhone abgebrochen oder abgelehnt |
| SCHON VERGEBEN | Das iPhone ist für eine andere Person registriert |
| LISTE VOLL | Es sind schon zehn Beacons registriert |
| SPEICHER VOLL | Der AKUDIKO hat zu wenig freien Speicher. Neu starten und wiederholen |

Während der Kopplung pausieren an diesem AKUDIKO das Aktivierungswort und die Beacon-Messung. Alarm, Wecker und Anruf brechen sie ab.

**Schlüssel von Hand eingeben:** Wer den Schlüssel (IRK) schon hat, wählt im Beacon-Dialog „Neues iPhone mit Schlüssel (IRK) registrieren“. Möglich sind 32 Hexadezimalziffern oder die Base64-Form aus der Schlüsselbundverwaltung eines Macs.

**Datenschutz:** Wer den Schlüssel kennt, kann das iPhone überall wiedererkennen. Er wird verschlüsselt übertragen, steht auf den AKUDIKOs und Ankern nur im Arbeitsspeicher und erscheint weder auf dem Display noch in Protokollen, Entitäten oder Diagnosedaten. Home Assistant speichert ihn in seiner Konfiguration, also auch in dessen Sicherungen. Ein iPhone nur mit dem Einverständnis seines Besitzers anlernen.

iPhones werden von AKUDIKOs, vom Raspberry Pi und von Ankern mit DODENA ANGIRA ab Version 0.2.0 oder DODENA ZIGARIA ab Version 0.3.0 gemessen. Diese Anker erhalten die Schlüssel von selbst, versiegelt für den einzelnen Anker. Mit älterer Firmware messen sie nur die übrigen Beacons.

### Ortungsansicht einrichten

1. **AKUDIKO:** Unter „AKUDIKO hinzufügen oder bearbeiten“ das Deck (-1 = KG bis 3 = DG) wählen und „Ortungsansicht auf diesem AKUDIKO freigeben“ aktivieren. Ohne Freigabe zeigt der AKUDIKO keine Orte, seine Messwerte werden aber verwendet.
2. **Beacon:** Im Beacon-Dialog „Ort dieses Beacons auf freigegebenen AKUDIKOs anzeigen“ aktivieren.
3. **Räume:** Unter „Räume für die Ortungskarte“ je Raum Deck, Ecke mit den kleinsten X-/Y-Werten, Breite, Tiefe und ein Kürzel eintragen. Alle Decks verwenden denselben Nullpunkt wie die Ankerkoordinaten. Zum Entfernen den Raum auswählen und „Raum von der Karte entfernen“ aktivieren.
4. **Raspberry Pi:** Im Dialog des Pi-Ankers ebenfalls das Deck wählen.

**Viele Räume und Anker auf einmal:** „Räume als Liste“, „Wände, Türen und Kamine als Liste“ und „Anker als Liste“ zeigen alle Einträge untereinander; jede Zeile lässt sich bearbeiten, hinzufügen und entfernen. Ein Anker muss dafür schon eingerichtet sein. Eine fertige Liste übernimmt ein Administrator unter **Entwicklerwerkzeuge → Aktionen**:

```yaml
action: dodena_akudiko.set_plan
data:
  rooms:
    - {area: Wohnzimmer, deck: 1, code: WZ, x: 0, y: 0, width: 4.2, depth: 3.8}
    - {area: Küche, deck: 1, code: KÜCH, x: 4.2, y: 0, width: 3, depth: 3.8, tiles: 0.5}
  walls:
    - {kind: brick, deck: 1, x: 4.2, y: 0, x2: 4.2, y2: 3.8}
    - {kind: door, deck: 1, x: 4.2, y: 2, x2: 4.2, y2: 2.8}
  anchors:
    - {anchor: Wohnzimmer, deck: 1, x: 1.2, y: 0.3, z: 4}
```

- `floor_loss` ist bei einem Raum die Dämpfung seines Fußbodens, neben `rooms` und `anchors` die jeder Decke im Haus, siehe „Decken“.
- `walls` ersetzt alle bisher eingetragenen Wände, Türen und Kamine, siehe „Wände“. Ohne `walls` bleiben sie, wie sie sind.
- Der Bereich `area` muss in Home Assistant bereits angelegt sein; Name oder ID genügt.
- `y` geht mit und ohne Anführungszeichen.
- `anchor` ist der Name aus „Anker als Liste“, z. B. „AKUDIKO Wohnzimmer“, ein Gerätename oder „Raspberry Pi“. Der Bereich allein genügt, wenn dort ein AKUDIKO oder nur ein Gerät steht.
- Nicht genannte Räume und Anker bleiben, wie sie sind. Bei einem Fehler wird nichts übernommen.
- Die Antwort weist auf überschneidende Räume, auf Anker außerhalb ihres Raums und auf Türen hin, die in keiner Wand liegen.

**Verwinkelte Räume:** Mehrere Zeilen mit demselben Bereich ergeben zusammen einen Raum. Alle Flächen müssen auf demselben Deck liegen. Eine Zeile in der Aktion ersetzt alle bisherigen Flächen dieses Raums. Insgesamt sind 40 Flächen möglich.

```yaml
    - {area: Flur, deck: 1, code: FLUR, x: 4.2, y: 0, width: 2.4, depth: 6.8}
    - {area: Flur, deck: 1, code: FLUR, x: 6.6, y: 5.8, width: 0.8, depth: 2.3}
```

**Nebengebäude und Gebäudeteile:** Räume und Anker haben das Feld „Gebäudeteil“ (`part`), z. B. „Garage“ oder „Westflügel“. Leer bedeutet Haupthaus.

- Karte und 3D-Ansicht zeigen nur das Haupthaus. Räume anderer Teile stehen in der Deckliste, und wer dort ist, wird mit dem Raum genannt.
- Zuerst entscheidet der Anker mit dem stärksten Empfang über den Gebäudeteil, dann zählen nur noch die Anker dieses Teils. So stören sich zwei Gebäude oder die Flügel eines Hauses nicht.
- Raum und Anker müssen denselben Gebäudeteil haben. Ein Anker ohne Koordinaten genügt, um den Raum zu erkennen.
- Den Beacon-Wecker berechnet AKUDIKO nur mit den Ankern des Haupthauses.

| Anker, die den Beacon empfangen | Anzeige |
|---|---|
| Ein Anker mit Deck | Deck und Raum des Ankers; bei mehr als etwa 4 m Entfernung als unsicher gekennzeichnet |
| Zwei Anker mit Koordinaten, auf beliebigen Decks | Wahrscheinlichstes Deck, wahrscheinlichster Raum und angenäherter Ort (Ring) |
| Drei oder mehr Anker mit Koordinaten und kalibrierter Beacon | Zusätzlich geschätzte Abweichung |

**So rechnet die Ortung:** AKUDIKO vergleicht für jede Stelle in den eingetragenen Räumen, wie stark der Beacon dort an allen Ankern ankommen müsste, und nimmt die Stelle, die am besten zu den Messwerten passt. Entfernung, Höhe der Anker und die Decken und Wände dazwischen zählen mit. Der angezeigte Ort liegt immer in dem Raum, der genannt wird.

- **Alle Räume eintragen**, auch die ohne Anker. Eine Stelle außerhalb der eingetragenen Räume kommt nicht infrage, außer rund um einen Anker, dessen Raum fehlt.
- **Höhe der Anker:** `z` in Metern, vom selben Nullpunkt aus wie bei den anderen Ankern. Der Beacon wird auf der Höhe der Anker seines Decks angenommen, auf einem Deck ohne Anker 3 m darüber oder darunter.
- **Deck ohne Anker:** wird nur selten erkannt. Mindestens ein Anker je Deck ist zu empfehlen.
- **Beacon kalibrieren:** ohne Kalibrierung bleibt jeder Raum als unsicher gekennzeichnet.

**Decken:** In den Optionen unter **Deckendämpfung für die Ortung** steht, wie stark eine Decke das Signal schwächt. Weicht der Fußboden eines Raums ab, dort „Dämpfung des Fußbodens“ eintragen.

| Decke | Richtwert |
|---|---|
| Holzbalken ohne schwere Füllung | 5 bis 6 dB |
| Holzbalken mit Lehm, Sand oder Schlacke | 8 bis 10 dB |
| Bad mit Estrich und Fliesen auf Holzbalken | 12 bis 15 dB |
| Beton | 15 bis 20 dB |

**Wände:** Unter „Wände, Türen und Kamine als Liste“ oder mit `walls` eintragen, was zwischen den Räumen steht. Ohne Eintrag zählen nur Entfernung und Decken. Am meisten bringt das bei Fluren und kleinen Räumen neben großen.

| `kind` | Bedeutung | Vorgabe |
|---|---|---|
| `brick` | Mauer oder Fachwerk | 3 dB |
| `drywall` | Trockenbau | 1,5 dB |
| `concrete` | Beton | 10 dB |
| `window` | Fenster oder Glaswand | 1,5 dB |
| `door` | Tür, eine Lücke in ihrer Wand | 0,5 dB |
| `chimney` | Kamin oder gemauerter Ofen | 4 dB |

- `x`, `y` und `x2`, `y2` sind Anfang und Ende der Wand, bei einem Kamin zwei gegenüberliegende Ecken. Es gilt das Koordinatensystem der Räume und Anker.
- Eine Wand darf durch das ganze Haus gehen. Türen kommen als eigene Zeilen dazu, höchstens 30 cm neben der Wandlinie. Offene Durchgänge und Balkenwerk weglassen.
- Die Außenwände sind nicht nötig, solange alle Anker im Haus stehen.
- **Eigener Wert:** `loss` in dB. Den Beacon 3 m vor einen AKUDIKO legen, einmal ohne und einmal mit der Wand dazwischen, und den Pegel vergleichen; der Unterschied ist die Dämpfung. Im Zweifel den kleineren Wert nehmen: Zu viel schadet mehr als zu wenig.
- **Fliesen** stehen beim Raum: `tiles: 1` für raumhoch, `0.5` für halbe Höhe. Raumhohe Fliesen erhöhen jede Wand des Raums um 2 dB, Türen nicht.
- Auf dem Weg zu einem anderen Deck zählen Wände nur halb, weil das Signal dort auch andere Wege findet.
- Möglich sind 150 Einträge. Karte und Würfel zeigen die Wände nicht.

Einige dB Abweichung machen wenig aus. Wände, Decken und Körper dämpfen das Signal; Abweichungen von mehreren Metern oder ein falsches Deck sind möglich. Die Ansicht eignet sich nicht für Sicherheits- oder Aufsichtszwecke. Der Beacon-Wecker verwendet weiterhin seine strengere eigene Berechnung.

Home Assistant sendet Orte nur an AKUDIKOs mit geöffneter Ortungsansicht. Diese Übertragung wird nicht im Verlauf gespeichert; der AKUDIKO verwirft sie beim Schließen der Ansicht. Räume werden nur gespeichert, wenn für den Beacon ein Gerätetracker aktiviert ist.

Ohne Daten nennt der AKUDIKO den Grund:

| Anzeige | Abhilfe |
|---|---|
| NICHT EINGETRAGEN | AKUDIKO in AKUDIKO hinzufügen (Abschnitt 3) |
| RAUM PRÜFEN | Der Bereich des AKUDIKOs in Home Assistant und in AKUDIKO muss übereinstimmen, als Gemeinschaftsraum oder Privatquartier eingetragen sein und darf nur einen AKUDIKO enthalten |
| BITTE AKTUALISIEREN | Firmware ab 0.1.21 installieren |
| NICHT FREIGEGEBEN | „Ortungsansicht auf diesem AKUDIKO freigeben“ aktivieren |
| KEIN BEACON FREI | „Ort dieses Beacons auf freigegebenen AKUDIKOs anzeigen“ aktivieren |
| WARTE AUF HA | Integration ist nicht geladen oder älter als 0.1.6: aktualisieren und Home Assistant neu starten |

### Beacon einer Person zuordnen

1. Im Beacon-Dialog „Gerätetracker mit dem Raum als Aufenthaltsort bereitstellen“ aktivieren. Es entsteht die Entität `device_tracker.beacon_<Beacon-ID>`.
2. In Home Assistant unter **Einstellungen → Personen** die Person öffnen und diesen Gerätetracker hinzufügen. Eine Person kann mehrere Beacons haben.

Solange der Beacon zuhause ist, meldet der Gerätetracker auch die Koordinaten der Zone „Zuhause“. Damit finden Integrationen, die vom Ort einer Person ausgehen, z. B. DB Info, auch zuhause ihren Start.

**Mehrere Beacons einer Person:** Eine Person erscheint auf Display und Karte immer nur einmal. Es zählt der Beacon, der sich zuletzt wirklich bewegt hat, z. B. das Handy in der Tasche und nicht die Uhr auf der Ladeschale. Das gilt für Ortung, „Wo ist …?“, Begrüßung, Erinnerungen, Anrufe und den roten Alarm. Beacons melden keine Bewegung; AKUDIKO schließt darauf aus deutlichen Änderungen des Signals über mehrere Messungen. Das dauert etwa eine bis zwei Minuten, und kleine Bewegungen im selben Raum bleiben unbemerkt. Ein anderer Beacon übernimmt erst, wenn der bisherige mindestens eine Minute still lag. AKUDIKO merkt sich den zuletzt bewegten Beacon über einen Neustart von Home Assistant hinweg. Hat sich noch keiner bewegt, zählt der mit dem besten Empfang.

| Zustand | Bedeutung |
|---|---|
| Name des Raums | Raum ist bekannt |
| Name des Raums (unsicher) | Raum ist nur vermutet, siehe unten |
| Zuhause | Beacon wird empfangen, dem Anker ist kein Raum zugeordnet |
| Abwesend | Seit drei Minuten kein Empfang, und kein anderer Tracker der Person, z. B. die App auf dem Handy, meldet „Zuhause“ |
| Unbekannt | Der Beacon liegt still, und ein anderer der Person zählt. Das Attribut `room` nennt weiter seinen Raum |

Die Person übernimmt den Raum als Zustand und zählt weiterhin zur Zone „Zuhause“, auch wenn zusätzlich das Handy zugeordnet ist. Ist der Beacon nicht mehr zu hören, bleibt der letzte Raum, solange das Handy „Zuhause“ meldet; danach gilt das Handy. Ein neuer Raum wird erst übernommen, wenn er sich 30 Sekunden lang bestätigt.

**Unsichere Ortung:** Der wahrscheinlichste Raum wird auch dann übermittelt, wenn andere Räume zusammen wahrscheinlicher sind oder der Beacon nicht kalibriert ist. Er ist dann gekennzeichnet: im Gerätetracker als „Küche (unsicher)“, auf dem AKUDIKO als „KÜCHE?“, in der Sprachantwort mit „vermutlich“. Auch ein Wechsel zwischen sicher und unsicher gilt im Gerätetracker erst nach 30 Sekunden. Die Attribute `room` (Raumname ohne Zusatz) und `unsure` eignen sich für Automationen; ein Vergleich des Zustands mit „Küche“ trifft bei unsicherer Ortung nicht zu.

**Bestehende Automationen prüfen:** Wer den Zustand der Person mit „home“ vergleicht, erhält jetzt z. B. „Küche“. Eine Automation wie „alle weg, also Licht und Heizung aus“ hält dann alle für abwesend, die in einem erkannten Raum sind. Stattdessen die Zone „Zuhause“ abfragen; das stimmt mit Beacon und mit Handy:

```jinja
{# mindestens eine dieser Personen ist zuhause #}
{{ ['person.anna', 'person.lukas']
   | select('in', state_attr('zone.home', 'persons') or [])
   | list | count > 0 }}
```

Für eine einzelne Person genügt `{{ 'zone.home' in (state_attr('person.anna', 'in_zones') or []) }}`, in der Oberfläche die Bedingung „Zone“.

**Einverständnis:** Für andere Personen den Gerätetracker nur mit deren Einverständnis aktivieren, da Home Assistant den Raumverlauf speichert.

## 10. Wetter

In den AKUDIKO-Optionen „Wetterquelle für die AKUDIKOs“ eine Wetter-Entität wählen, z. B. die der Integration Open-Meteo. Sie muss eine stündliche und eine tägliche Vorhersage liefern. Die Integration überträgt die Daten an alle AKUDIKOs; die AKUDIKOs selbst rufen nichts aus dem Internet ab.

Hoch oder runter wischen oder das Feld unten links antippen wechselt die Ansicht. Nach zwei Minuten ohne Berührung erscheint wieder JETZT.

| Ansicht | Anzeige |
|---|---|
| JETZT | Aktuelles Wetter, die nächsten fünf Stunden und der nächste Tag |
| SCAN | Temperatur und Regen der nächsten 24 Stunden mit höchstem und niedrigstem Wert. Antippen einer Stunde zeigt Wettersymbole und ihre Werte, ein Tippen neben die rote Linie geht eine Stunde weiter oder zurück. Ein Tippen auf die Werte rechts oder 15 Sekunden ohne Berührung führen zurück |
| TAGE | Sechs Tage mit Wettersymbol, Höchst- und Tiefstwert und Regenstufe |

## 11. Hausalarm und Flurlicht

In AKUDIKO-Optionen „Hausalarm und Flurlicht“ die vorhandenen HA-Rauchmelder (binary_sensor mit device_class smoke) und die Flur-Lichtbänder (light) auswählen. Rauch löst auf allen korrekt registrierten und erreichbaren AKUDIKOs Rot aus, ebenso eine extreme amtliche Warnung (Abschnitt 12). Das Flurlicht wird mit 100 % Helligkeit eingeschaltet. Als gelben Alarm oder zum manuellen Rücksetzen die Admin-Aktion `dodena_akudiko.set_alert` mit Gelb bzw. Normal verwenden. Solange ein konfigurierter Melder „on“ ist, bleibt Rot gesperrt gegen Herabstufung. Beim Rücksetzen bleibt Flurlicht absichtlich an; separat ausschalten. AKUDIKOs, die sich wieder verbinden, übernehmen den aktiven Alarm.

### Roter Alarm per Sprache

„Hey Akudiko, roter Alarm“ löst Rot auf allen AKUDIKOs aus, „Alarm beenden“ setzt jeden Hausalarm zurück. Beides dürfen nur der **Captain und Nummer 1**. Ihre Beacons in den Optionen „Captain und Nummer 1“ auswählen. Entscheidend ist, wessen Beacon dem gefragten AKUDIKO am nächsten ist; ist jemand anderes näher, wird abgelehnt.

Versteht die Spracherkennung nur etwas Ähnliches wie „Roter Alarm“, z. B. „Roter Lauch“, fragt AKUDIKO den Captain oder Nummer 1: „Roten Alarm auslösen?“ Erst ein deutliches „Ja“ innerhalb von einer Minute löst ihn aus. Zuverlässiger erkannt werden längere Sätze wie „Löse roten Alarm aus“ oder „Alarmstufe Rot“.

Während eines Alarms hört der AKUDIKO nicht auf das Aktivierungswort. Zum Sprechen **auf das Display tippen**: Der Ton dieses Geräts pausiert, bis die Anfrage beendet ist, höchstens 30 Sekunden. Solange ein Rauchmelder Rauch meldet, lässt sich der Alarm nicht beenden.

Ein Beacon zeigt nur, dass jemand in der Nähe ist, nicht wer spricht. iBeacons lassen sich nachahmen. Die Regel ist eine Bediensperre im Haushalt, kein Zugangsschutz.

Die Töne für Alarm, Warnung, Bestätigung, Anruf, Wecker, Private Mode, Night Mode und Display aus gehören zur Firmware. Andere Audiodateien können über Profilsubstitutionen `red_alert_sound`, `yellow_alert_sound`, `confirm_sound`, `private_sound`, `night_sound`, `display_off_sound` und `warning_sound` (WAV, 16 kHz, Mono, 16 Bit) konfiguriert werden. Der Weckton `alarm.wav` stammt vom Betreiber und ist kein eigenes Signal des Projekts; vor einer Veröffentlichung die Nutzungsrechte klären. Der Hausalarm ist eine zusätzliche Anzeige/Tonausgabe, kein Ersatz für eigenständig funktionierende geprüfte Rauchwarnmelder oder eine verlässliche Notbeleuchtung. Bei Strom-, WLAN-, HA- oder Hardwareausfall ist die Zusatzfunktion nicht garantiert.

## 12. Amtliche Warnungen (NINA)

Die Integration [NINA](https://www.home-assistant.io/integrations/nina) in Home Assistant mit dem eigenen Landkreis oder der eigenen Stadt einrichten; AKUDIKO findet sie selbst. Jede neue Warnung öffnet einmalig die Ansicht „Warnungen“ auf allen AKUDIKOs und gibt einen Ton, auch im Night Mode und bei ausgeblendeter Ansicht. Ein Tippen schließt sie. War das Display dunkel, geht es nach einer Minute ohne Berührung wieder aus. Schwere und extreme Warnungen erscheinen in Rot, mittlere in Gelb.

Danach wird die neue Warnung in jedem Raum mit AKUDIKO einmal vorgelesen: Stufe, Art und Gültigkeit. Im Night Mode werden nur extreme vorgelesen; bei zwei Geräten im Raum genügt es, wenn eines im Night Mode ist. Auf „Was sind die aktuellen Warnungen?“, „Gibt es Warnungen?“ oder „Lies mir die Warnungen vor“ liest AKUDIKO alle gültigen vor, die schwerste zuerst, und öffnet die Ansicht. „Zeige mir die Warnungen“ öffnet nur die Ansicht.

In den Optionen „Amtliche Warnungen (NINA)“ lässt sich festlegen, ab welcher Warnstufe gemeldet wird. Geringere Warnungen stehen dann nur in der Ansicht und werden auf Nachfrage vorgelesen. NINA fragt alle fünf Minuten nach. Das ersetzt weder Sirene noch Warn-App: Ohne Internet, Home Assistant oder WLAN kommt nichts an.

### Extreme Warnungen

Eine neue Warnung der höchsten Stufe „extrem“ löst den roten Alarm aus, auch im Night Mode und im Ruhemodus:

1. Warnton und Ansicht erscheinen auf allen AKUDIKOs, und die Warnung wird in jedem Raum vorgelesen.
2. Danach beginnt der rote Alarm, spätestens nach 45 Sekunden. Er läuft, bis ihn jemand beendet, siehe Abschnitt 11.
3. Nach dem Alarm wird die Warnung noch einmal vorgelesen, zusammen mit anderen neuen.

Kommt zu einer laufenden extremen Warnung nur eine Aktualisierung mit demselben Titel, wird sie vorgelesen, löst aber keinen neuen Alarm aus. Auch eine Probewarnung, z. B. am Warntag, löst den Alarm aus, wenn sie als extrem eingestuft ist.

### Ruhemodus

In den Optionen **Ruhemodus** die AKUDIKOs auswählen, auf denen es zu bestimmten Zeiten still bleiben soll, z. B. in Kinderzimmern. Dort geben neue Warnungen dann keinen Ton, werden nicht vorgelesen und öffnen keine Ansicht. Extreme Warnungen, der Feueralarm und jeder von Hand ausgelöste Alarm kommen trotzdem an. Nach der Ruhezeit werden die Warnungen nicht nachgeholt; sie stehen in der Ansicht „Warnungen“.

| Einstellung | Wirkung |
|---|---|
| Ruhe von, Ruhe bis | Gilt jeden Tag, auch über Mitternacht |
| Entität | Ruhe, solange sie an ist. Fällt sie aus, gilt ihr letzter Zustand |

Eines von beiden genügt. Der **Captain und Nummer 1** können den Ruhemodus an jedem AKUDIKO für alle gewählten ändern:

| Gesagt | Wirkung |
|---|---|
| „Ruhemodus aus“ | Hebt ihn bis zum Ende der laufenden Ruhezeit auf |
| „Ruhemodus an“ | Gilt sofort, und zwar bis zum Ende der nächsten Ruhezeit oder bis „Ruhemodus aus“ |
| „Ist der Ruhemodus an?“ | Darf jeder fragen |

Nach einem Neustart von Home Assistant gelten wieder die Einstellungen.

## 13. Lernplan (MATHEMARCH)

Ist die Integration DODENA MATHEMARCH eingerichtet, zeigt die Ansicht „Mathemarch“ je Kind Lernzeit und Fortschritt von heute, offene Aufgaben oder die nächste Einheit sowie die nächste Klassenarbeit. Zuerst erscheint das Kind, dessen Beacon dem AKUDIKO am nächsten ist; dafür muss der Vorname der Person oder die Beacon-ID mit dem Vornamen des Kindes übereinstimmen. Hoch oder runter wischen öffnet den **Lernplan** des Kindes: offene Aufgaben mit Minuten, Fach und Tätigkeit, drei je Seite. Er stammt aus der Aufgabenliste, die in MATHEMARCH beim Kind ausgewählt ist. Überfällige Aufgaben sind rot und stehen zuerst, alles ohne Lernzeit ist mit HA (Hausaufgabe) gekennzeichnet. Lerneinheiten späterer Tage erscheinen erst an ihrem Tag. WEITER wechselt das Kind. Der Lernplan ist nur eine Anzeige; erledigt wird in Home Assistant.

Noten und persönliche Rückmeldungen werden nicht gelesen, auch nicht die Beschreibungen der Aufgaben. Gezeigt werden aber die Titel **aller** offenen Aufgaben der Liste, auch selbst eingetragene. Was angezeigt wird, kann jeder im Raum sehen.

**Vokabeln:** Ab MATHEMARCH 0.2.4 gehören die offenen Vokabeln dazu. Alle Zahlen kommen aus MATHEMARCH. Ab Version 1.0.2 ist offen, was MATHEMARCH für heute einteilt, abzüglich der schon gelernten Karten. Das sind nie mehr, als phase6 empfiehlt, als das Limit unter „Maximale Vokabeln pro Tag“ in DODENA phase6 erlaubt und als in die Lernzeit passen. Der Rest bleibt in phase6 und folgt an den nächsten Tagen. Vor dem ersten Tagesplan sagt AKUDIKO, dass er noch fehlt. Im Lernplan hat jede Sammlung einen eigenen Block mit geschätzten Minuten und Kartenzahl. Ab MATHEMARCH 1.0.1 sagt AKUDIKO dazu, von wann die Zahlen sind, z. B. „Stand 14:20 Uhr“. DODENA phase6 fragt tagsüber alle 15 Minuten nach; wer gerade fertig geworden ist, kann so lange noch als offen gelten.

**Fragen der Kinder** beantwortet AKUDIKO ohne Sprachmodell:

| Satz | Antwort |
|---|---|
| „Wie viele Vokabeln in Englisch 4 offen?“ | Anzahl und Minuten nur für dieses Buch |
| „Wie viele Vokabeln habe ich noch?“, „Wie lange brauche ich noch?“ | Alle Bücher |
| „Bin ich mit Französisch fertig?“, „Hat Lukas alle Aufgaben erledigt?“ | Ja oder Nein mit dem Rest |
| „Wie viele Vokabeln habe ich heute gelernt?“, „Wann habe ich zuletzt gelernt?“ | Übung von heute, letzter Tag |
| „Wie viele Sekunden braucht Lukas pro Vokabel?“ | Gemessen von phase6 in den letzten 14 Tagen, mit „heute“ nur von heute |
| „Und in Latein?“, „Und Lukas?“ | Dieselbe Frage für ein anderes Buch oder Kind, eine Minute lang |

Gefragt hat das Kind, dessen Beacon dem AKUDIKO am nächsten ist, sonst das Kind, dessen Name im Bereich des AKUDIKO vorkommt. Ist es nicht klar, fragt AKUDIKO „Für wen?“. Das Fach eines Buchs kommt aus der Zuordnung in den phase6-Optionen von MATHEMARCH, die Zahl aus dem Titel. Abfragen kann AKUDIKO Vokabeln nicht.

**Hausaufgaben:** Das Datum, mit dem die Schule eine Aufgabe eingetragen hat, wird weder gezeigt noch vorgelesen. Hausaufgaben aus Fächern, die in MATHEMARCH beim Kind unter „Nicht belegte Fächer“ stehen, lässt AKUDIKO weg.

## 14. Dashboard-Karten

Die Integration bringt zwei Karten mit. Nach dem Neustart die Browserseite einmal neu laden, dann im Dashboard **Karte hinzufügen** und nach „AKUDIKO“ suchen. In YAML:

```yaml
type: custom:akudiko-status-card
---
type: custom:akudiko-location-card
```

- **AKUDIKO Status:** alle AKUDIKOs und weiteren Anker mit Akku, Version, WLAN, Private Mode, Night Mode, nächstem Wecker und Alarm. „Update offen“ bedeutet, dass ein anderer AKUDIKO eine neuere Firmware hat. Administratoren öffnen mit einem Tippen das Gerät.
- **AKUDIKO Ortung:** 3D-Ansicht, Deckliste und Karte mit Vergrößerung für Beacons, deren Ortsanzeige freigegeben ist. Administratoren sehen sie immer, weitere Benutzer nur, wenn sie in den Optionen „Dashboard-Karten“ ausgewählt sind. Die Integration prüft das bei jeder Abfrage. Ist ein Beacon gerade nicht zu hören, bleibt sein letzter Ort blasser und gestrichelt stehen; nach 15 Minuten steht „Zuletzt“ dabei. Ist die Person außer Haus, steht dort „Unterwegs“. Punktierte Linien führen von der Position zu den Ankern, aus denen sie berechnet ist; blasse Linien gehören zu Ankern auf anderen Decks, in der Karte steht dort deren Deck, z. B. D2.

Beide Karten akzeptieren `title`. Die Schrift Antonio liegt der Integration bei (SIL Open Font License, siehe `frontend/OFL.txt`). Die Schriften Inter für das Design „Reduktion“ und Montserrat für „Vierkreis“ stehen unter derselben Lizenz und werden beim Kompilieren von Google Fonts geladen.

## 15. DODENA-Integrationen per Sprache

AKUDIKO findet installierte DODENA-Integrationen selbst. In den Optionen **DODENA-Integrationen** lässt sich jede einzeln abwählen. Eine Freigabe einzelner Entitäten ist dafür nicht nötig.

| Integration | Beispiel | Wer darf fragen |
|---|---|---|
| KATHARCH | „Wann wurde das Bad gewischt?“, „Reinige die Küche“, „Sauge das Bad“, „Was macht der Saugroboter?“, „Welche Räume müssen noch gereinigt werden?“ | jeder |
| Home Inventory ab 0.1.16 | „Wie viel Waschpulver ist noch da?“ | jeder |
| ZIGARIA | „Wie viel Weichspüler ist noch da?“ | jeder |
| MATHEMARCH | „Was muss Lukas heute lernen?“, „Was ist bei Lukas noch offen?“, „Welche Lernaufgaben sind noch offen?“, „Wie viele Vokabeln sind bei Lukas offen?“, weitere Fragen in Abschnitt 13, „Führe die Lernplanung durch“ | jeder |
| phase6 | Übungszeit und Übungstage, nur über das Sprachmodell; alles zu den Vokabeln kommt aus MATHEMARCH | jeder |
| Hot Water Heat Pump | „Ist noch genug warmes Wasser da?“ | jeder |
| Zyxel | „Gibt es neue Geräte im WLAN?“ | Captain und Nummer 1, mit Code |
| SOMA | „Wie habe ich geschlafen?“, „Was wiege ich?“ | nur der Captain, mit Code |

Diese Sätze beantwortet AKUDIKO selbst. Andere Formulierungen übernimmt das Sprachmodell und erhält dafür die nötigen Werte, auch die aus SOMA. Noten, Kenntnisstand und persönliche Rückmeldungen aus MATHEMARCH sowie Hardware- und IP-Adressen aus Zyxel werden nie weitergegeben.

**Reinigung:** Räume heißen wie in KATHARCH oder wie ihr Bereich. Kann der Roboter nicht sofort starten, sagt AKUDIKO, dass der Raum vorgemerkt ist. Privatquartiere lassen sich nur von innen oder mit Autorisierung reinigen (Abschnitt 8). Nur Saugen oder nur Wischen setzt im Raumprofil von KATHARCH eine feste Reinigungsart voraus.

**Saugroboter:** „Welchen Auftrag hat Robbi?“, „Was macht Robbi gerade?“ oder „Wo ist Robbi?“ beantwortet AKUDIKO aus dem Reinigungsplan von KATHARCH: den Raum, der gerade gereinigt wird, die folgenden und die vorgemerkten mit dem Grund, aus dem sie warten. Der Roboter heißt wie seine Entität in Home Assistant; „der Saugroboter“ geht auch. Kommen für einen wartenden Raum mehrere Roboter infrage, sagt AKUDIKO das dazu.

**Lernplanung:** „Führe die Lernplanung durch“ oder „Starte die Lernplanung für Lukas“ löst in MATHEMARCH dasselbe aus wie die Taste „Lernplanung jetzt ausführen“. Der Bestätigungston kommt, wenn sie fertig ist. Dauert sie länger als acht Sekunden, sagt AKUDIKO, dass sie läuft; scheitert sie, nennt er die Quelle, die nicht erreichbar war. Neue Werte erscheinen nach spätestens einer Minute.

**Offene Aufgaben:** Die Antwort enthält Lernaufgaben, Hausaufgaben und Vokabeln, bei jeder üblichen Formulierung und auch über das Sprachmodell. Sagt AKUDIKO „MATHEMARCH nennt keine Vokabeln“, fehlt dort die Zuordnung der Kinder zu phase6 oder MATHEMARCH ist älter als 0.2.4.

**Vorrat buchen:** „Ich habe eine Packung Waschpulver verbraucht“ oder „Buche zwei Packungen Reis ein“. AKUDIKO nennt Artikel, Menge und Lagerort und fragt nach. Passt kein Artikel genau, nennt er den ähnlichsten, z. B. „Klarspieler finde ich nicht. Meinst du Klarspüler?“ (Home Inventory ab 0.1.17). Gebucht wird nur nach einem deutlichen „Ja“ am selben Gerät innerhalb von einer Minute, jeder andere Satz bricht ab. Artikel mit Haltbarkeitsdatum oder Charge direkt in Home Inventory einbuchen. Bestellen und Löschen sind nicht möglich. Buchen setzt ein Sprachmodell voraus.

**Persönliche Werte:** Entscheidend sind der Beacon, der dem gefragten AKUDIKO am nächsten ist, und der Autorisierungscode dieser Person (Abschnitt 8). Mithören kann jeder im Raum. Spricht danach jemand anderes weiter, beginnt für das Sprachmodell ein neues Gespräch ohne diese Werte. Im Sprachprotokoll stehen sie nicht. Home Assistant selbst zeigt Administratoren die letzten Anfragen in der Fehlersuche des Sprachassistenten. Dieselbe Regel gilt für Entitäten von SOMA und Zyxel, die einzeln freigegeben sind. SOMA-Werte müssen in SOMA nicht veröffentlicht werden.

## 16. Familienkalender

In den Optionen **Familienkalender** die Kalender auswählen, die jeder hören und sehen darf, auch mehrere, z. B. Familie, Feiertage und Geburtstage. Persönliche Kalender gehören zur Person (Abschnitt 8); sie erscheinen nie auf dem Display.

| Gesagt | Wirkung |
|---|---|
| „Was steht morgen an?“, „Welche Termine haben wir nächste Woche?“ | Liest die Termine vor |
| „Was steht heute an?“ | Startet das Tagesbriefing (Abschnitt 24) |
| „Wann kommt der Restmüll?“, „Wann ist Lukas nächster Zahnarzttermin?“ | Sucht in Titel und Ort und nennt den nächsten passenden Termin der kommenden 90 Tage |
| „Was habe ich morgen vor?“ | Mit den eigenen Kalendern, nach dem Autorisierungscode |
| „Trag am Dienstag um 14:30 Uhr Zahnarzt ein“ | Bereitet einen Termin vor und fragt nach |

**Termine eintragen:** Unter „Kalender für neue Termine“ den Kalender wählen. Er muss Einträge annehmen; die Integration Google Kalender braucht dafür Lese- und Schreibzugriff. AKUDIKO nennt Titel, Tag, Uhrzeit und Dauer und fragt „Soll ich das eintragen?“. Eingetragen wird nach „Ja“, „Ja, trag ein“ oder „Eintragen“ innerhalb von einer Minute, jeder andere Satz bricht ab. Ohne Uhrzeit gilt der ganze Tag, ohne Dauer eine Stunde. Überschneidungen im selben Kalender nennt er vorher. Passt der gesagte Wochentag nicht zum Datum, fragt er nach dem richtigen Tag. Ändern und Löschen geht nur im Kalender selbst. Eintragen setzt ein Sprachmodell voraus.

**Ansicht „Kalender“:** Hoch oder runter wischen oder das Feld unten links wechselt zwischen HEUTE und WOCHE.

| Ansicht | Anzeige |
|---|---|
| HEUTE | Laufende und kommende Termine, drei je Seite; der laufende ist rot, vergangene fehlen. Ganztägige stehen am Ende |
| WOCHE | Zahl der Termine je Tag, ganztägige hell. Ein Tippen auf einen Tag öffnet seine Liste, ZURÜCK führt zur Woche |

Nach zwei Minuten ohne Berührung erscheint wieder HEUTE. Das Display zeigt höchstens neun Termine je Tag und kürzt lange Titel; „4 VON 6“ bedeutet, dass zwei vorbei sind oder fehlen. Neue Termine erscheinen nach spätestens fünf Minuten, bei Google zusätzlich erst nach dessen Abgleich mit Home Assistant.

### Erinnerungen

Home Assistant gibt die im Kalender eingestellten Erinnerungen nicht weiter. Der Vorlauf steht deshalb in den Optionen **Kalender-Erinnerungen**, getrennt für jeden Kalender: 5 Minuten bis 2 Stunden oder aus, Vorgabe 15 Minuten. Ganztägige Termine werden am Vorabend ab 19 Uhr angesagt, mehrtägige nur vor dem ersten Tag.

| Lage | Verhalten |
|---|---|
| Vorname einer Person im Titel, z. B. „Zahnarzt Lukas“ | Ansage am AKUDIKO, der ihren Beacon am stärksten empfängt |
| Kein Name im Titel | Ansage an jedem AKUDIKO, bei dem gerade ein Beacon ist; die übrigen zeigen einen Hinweis |
| Betroffene Person nicht erreichbar, oder niemand da | Hinweis auf allen Displays |
| Night Mode | Hinweis statt Ansage |
| Persönlicher Kalender | Nur bei der eigenen Person und ohne Titel: „Du hast in 15 Minuten einen Termin.“ Kein Hinweis auf dem Display |

Der Hinweis erscheint auf der Uhr, bis der Termin beginnt oder jemand das Display antippt. Klingelt gerade ein Wecker oder läuft eine Anfrage, folgt die Ansage danach.

## 17. Aktivierungswort „Hey Akudiko“

Das Modell ist Teil der Firmware, dafür ist nichts einzurichten. Reagiert ein AKUDIKO auf ähnliche Sätze, die mit „Hey“ beginnen, die Schwelle erhöhen, z. B. auf 65 %.

### Eigenes Modell verwenden

Ein anderes Modell in Home Assistant ersetzt das eingebaute auf allen Geräten, auch nach deren Neustart und ohne Flashen. Die Übertragung ist verschlüsselt.

1. Auf [microwakeword.com](https://microwakeword.com) ein Modell mit deutschen Stimmen erstellen lassen. Deutsche Stimmen lesen „Hey“ oft als „Hee“; `Hay Akudiko` wird richtig gesprochen. Die Lautschrift soll mit `/hˈɛɪ` beginnen.
2. Die JSON-Datei in `hey_akudiko.json` umbenennen. Die `.tflite`-Datei behält den Namen, der darin unter `model` steht.
3. Beide Dateien nach `/config/dodena_akudiko/` kopieren. Den Ordner bei Bedarf anlegen.
4. Nach etwa einer Minute meldet der Sensor „AKUDIKO Aktivierungswort Modell“ statt „eingebaut“ eine Versionsnummer. Bei Problemen, z. B. einer fehlenden `.tflite`-Datei, steht der Grund im Protokoll von Home Assistant.

Verwendbar sind Modelle der Version 2 mit 10 ms Schrittweite bis 256 KB. Die Schwelle übernimmt AKUDIKO beim ersten Laden aus dem Modell. Sind beide Aktivierungswörter gewählt, laufen ihre Modelle parallel; reagiert ein Gerät dadurch träge, nur eines wählen oder die Aussprache von „Computer“ auf eine Sprache beschränken.

### Anlernen mit eigenen Aufnahmen

Das Gerät kann nicht selbst trainieren, aber passende Aufnahmen sammeln: Ansicht „Über“ → **MENÜ** → **HEY AKUDIKO** → **ÄNDERN**.

1. Die Person mit dem nächsten Beacon ist vorgewählt, Antippen wechselt sie. **START** beginnt.
2. Zwanzigmal „Hey Akudiko“ sagen, sobald das große Feld rot **SPRICH** zeigt: je fünfmal nah, aus drei Metern, leise und mit Hintergrundgeräusch. Zu leise, übersteuerte oder abgeschnittene Aufnahmen verwirft das Gerät und wiederholt sie.
3. Die Aufnahmen liegen danach als WAV-Dateien in `/config/dodena_akudiko/aufnahmen/`. Sie lassen sich als „Personal samples“ in einem Trainer wie [microWakeWord Trainer](https://github.com/TaterTotterson/microWakeWord-Trainer-Nvidia-Docker) verwenden, der einen eigenen Rechner braucht. Das neue Modell wie oben bereitstellen.

**TEST** prüft zehn Versuche und schlägt bei zu wenigen Treffern eine niedrigere Schwelle vor; **ÄNDERN** übernimmt sie. Die Schwelle gilt für alle Personen, deshalb vor dem Ändern jede einmal testen lassen.

### Datenschutz

Aufgenommen wird nur auf dieser Seite und nach einem Druck auf START, nie im Private Mode. Die Aufnahmen gehen verschlüsselt vom Gerät an Home Assistant und an keinen anderen Dienst; sie sind aber in den Sicherungen von Home Assistant enthalten. Stimmen anderer Personen nur mit deren Einverständnis aufnehmen, bei Kindern mit dem der Eltern. In den Optionen „Aktivierungswort Hey Akudiko“ lassen sie sich je Person löschen.

Bricht das Anlernen oder der Filtertest mit NICHT GESPEICHERT oder NICHT GESENDET ab, steht der Grund im ESPHome-Log („Transfer failed“) und im Protokoll von Home Assistant.

Home Assistant öffnet für die Übertragung kurzzeitig einen zufälligen TCP-Port und nimmt dort nur das erwartete Gerät mit dem passenden Einmalschlüssel an. Das Gerät muss Home Assistant im Heimnetz direkt erreichen. In einem Docker-Container ist dafür `network_mode: host` nötig.

## 18. Haustürklingel

Ein AKUDIKO kann den Klang der Haustürklingel lernen und gibt ihn an die anderen weiter. Hört einer die Klingel, zeigen die AKUDIKOs das Bild einer Kamera aus Home Assistant, und wer sie nicht selbst gehört hat, spielt einen Klingelton. Die Klingel selbst muss nicht in Home Assistant sein.

### Einrichten

1. In den AKUDIKO-Optionen **Haustürklingel: Kamera und Ton** öffnen, Kamera und Anzeigedauer (10 bis 120 Sekunden) wählen.
2. An einem AKUDIKO, der die Klingel gut hört, **Über → MENÜ → KLINGEL ANLERNEN → ÄNDERN** öffnen und **START** antippen.
3. Fünfmal klingeln, jeweils mit einer Pause von ein paar Sekunden. Zwischen zwei Klingelzeichen sind zwei Minuten Zeit. Stimmen oder die Tür dazwischen stören nicht: Es zählt, was sich fünfmal gleich wiederholt und keinem anderen Geräusch ähnelt.
   Zeigt das Display nach dem Klingeln **KLANG WAR ANDERS**, ohne dass der Zähler steigt, ist die Klingel dort zu leise. Dann einen näheren AKUDIKO nehmen.
4. AKUDIKO fragt **NEUER TON?** und bietet die Aufnahme als Klingelton an: **HÖREN** spielt sie, **JA** nimmt sie für alle AKUDIKOs, **NEIN** lässt den bisherigen Ton.
5. Bei der Anzeige **GELERNT** zur Probe noch einmal klingeln.

Einmal anlernen genügt: Die anderen bekommen das Muster nach wenigen Sekunden und zeigen auf derselben Seite **VERTEILT**. Klingt die Klingel in einem Raum ganz anders oder wird sie dort überhört, den Klang an diesem AKUDIKO zusätzlich anlernen. Er zeigt dann **EIGENES MUSTER** und nutzt immer sein eigenes. Während ein AKUDIKO lernt, hören die anderen nicht auf die Klingel.

**BILD** auf derselben Seite zeigt das Kamerabild nur an diesem AKUDIKO, ohne dass jemand klingelt. Antippen der Mitte blättert weiter, sofern es etwas zu zeigen gibt: zum eigenen Muster und zu den Gegenbeispielen, beide mit **LÖSCHEN**.

- **Ganzes Bild:** Zuerst erscheint das ganze Bild in seinem eigenen Format, bei 16:9 über die volle Breite. Nur die vier Ecken liegen außerhalb des runden Displays.
- **Ausschnitt:** Antippen zeigt einen quadratischen Teil des Bilds auf dem ganzen Display, noch einmal Antippen wieder das ganze Bild. Lage und Vergrößerung des Ausschnitts stehen in den Optionen.

### Zuhören und Melden

In den AKUDIKO-Optionen unter **Haustürklingel: Zuhören und Melden**:

| Einstellung | Bedeutung |
|---|---|
| Auf die Klingel hören | AKUDIKOs, die mithören; Vorgabe sind alle |
| Muster für die anderen | Wessen Muster verteilt wird, wenn mehrere die Klingel gelernt haben; „Automatisch“ nimmt das erste |
| Melden, wenn gehört von mindestens | **1 AKUDIKO** (Vorgabe), **Automatisch** oder **2** und mehr |
| Wenn es klingelt | Je AKUDIKO zum Ankreuzen: **Bild**, **Leiser Ton**, **Lauter Ton**; Vorgabe sind Bild und lauter Ton |
| Ruhezeit | Zeitraum, für den eine eigene Auswahl gilt |
| Ruhezeit: melden, wenn gehört von mindestens | Eigener Wert für diese Zeit, Vorgabe 2 |
| Wenn es in der Ruhezeit klingelt | Dieselbe Auswahl je AKUDIKO für diese Zeit; Vorgabe ist nichts |

- Alles ist frei kombinierbar. Ohne Haken macht ein AKUDIKO nichts. Der leise Ton hat 40 % der am Gerät eingestellten Lautstärke; sind beide Töne angekreuzt, gilt der laute. Wer die Klingel selbst gehört hat, spielt keinen Ton.
- **Night Mode:** Ein AKUDIKO im Night Mode richtet sich zu jeder Uhrzeit nach der Auswahl für die Ruhezeit. Ist die Ruhezeit ausgeschaltet, meldet er dort nichts. Das Bild erscheint in Rot und mit der Helligkeit des Night Mode; ein dunkles Display wird danach wieder dunkel.

- **Automatisch:** Ist ein AKUDIKO sicher, genügt er. Klang es nur ähnlich, muss ein zweiter die Klingel innerhalb von zwei Sekunden auch gehört haben.
- Es zählen nur AKUDIKOs, die gerade zuhören können, im Private Mode also nicht. Sind es weniger als verlangt, genügen diese.
- Wer **innerhalb einer Minute noch einmal klingelt**, wird auch dann gemeldet, wenn zu wenige AKUDIKOs es gehört haben. Dafür muss beide Male ein AKUDIKO sicher gewesen sein; klang es nur ähnlich, zählt es nicht.
- Die Seite zeigt je AKUDIKO, was er kennt, und die letzten fünf Klingelzeichen, z. B. „gehört von Bad – nicht gemeldet, 1 von 2“. „(unsicher)“ heißt, dass es nur ähnlich klang. Daran lässt sich ablesen, welcher Wert passt.

### Fehlalarme

Kam die Meldung von einem anderen Geräusch, z. B. aus dem Fernseher, unter dem Bild **FALSCH** antippen oder nach dem Aktivierungswort „Das war nicht die Klingel“ sagen. Das geht an jedem AKUDIKO, bis fünf Minuten danach. Home Assistant weiß, wer das Geräusch für die Klingel gehalten hat; nur diese AKUDIKOs merken es sich als Gegenbeispiel.

| Anzeige | Bedeutung |
|---|---|
| GEMERKT | Dieses Geräusch löst nicht mehr aus |
| ZU ÄHNLICH | Es klingt wie die Klingel selbst und wird nicht gemerkt, sonst bliebe die echte Klingel stumm |
| NICHTS GEHÖRT | Es gab in den letzten fünf Minuten keine Meldung |

Jeder AKUDIKO merkt sich höchstens acht Gegenbeispiele, das älteste fällt heraus. Beim neuen Anlernen bleiben sie erhalten, außer sie gleichen dem neuen Klang. Klingen Klingel und Fernseher gleich, hilft **2** oder mehr unter „Melden, wenn gehört von mindestens“.

### Klingelton

Jeder AKUDIKO, der die Klingel nicht selbst gehört hat, spielt sofort zweimal einen Ton. Welcher das ist, steht in den AKUDIKO-Optionen unter **Haustürklingel: Kamera und Ton**:

| Klingelton | Bedeutung |
|---|---|
| Anrufton | Vorgabe, ohne neues Anlernen |
| Aufnahme der Klingel | Beim Anlernen mit **JA** übernommen, höchstens 5 Sekunden lang |
| Eigener Ton | Tondatei, unter „Eigener Ton“ ausgewählt, z. B. MP3, M4A oder WAV; davon die ersten 5 Sekunden |

- **Je AKUDIKO** gibt es den Schalter „AKUDIKO Klingelton“ und den Regler „Klingelton Lautstaerke“.
- **Still** bleibt ein AKUDIKO ohne angekreuzten Ton, bei stummem Lautsprecher, während eines Sprachdialogs oder Anrufs und bei Wecker oder Alarm.
- **Erneutes Klingeln** zählt, sobald die Töne vorbei sind, frühestens etwa acht Sekunden nach dem letzten. Bis dahin hört kein AKUDIKO auf die Klingel, damit er nicht den Ton eines anderen dafür hält.
- Kommt eine Aufnahme oder ein eigener Ton nicht an, spielt der AKUDIKO den Anrufton.

### Verhalten

- Zuerst erscheint **ES KLINGELT**, das Bild folgt, sobald die Kamera liefert. Bei Kameras, die ihren Videostrom erst öffnen müssen, dauert das einige Sekunden. **Videostrom offen halten** verkürzt das, belastet aber Home Assistant und die Kamera dauerhaft.
- Das Bild wird bis zu viermal je Sekunde erneuert, je nach Kamera und WLAN auch seltener. **OK** unter dem ganzen Bild oder Wischen schließt es an diesem AKUDIKO; er zeigt dann eine Minute lang kein weiteres Klingeln an.
- Alarm, klingelnder Wecker, Anruf und Sprachdialog haben Vorrang.
- Hat die Kamera keinen nutzbaren Videostrom, holt AKUDIKO einzelne Bilder. Ohne Kamera in den Optionen erscheint nur **ES KLINGELT** mit **KEINE KAMERA GEWÄHLT**.
- Erkennt ein AKUDIKO den Klang mehr als viermal in zehn Minuten, ist es wahrscheinlich nicht die Klingel. Er überhört ihn dann eine halbe Stunde, und die Seite zum Anlernen zeigt **PAUSIERT**. Dann das Geräusch mit **FALSCH** melden, neu anlernen oder die Empfindlichkeit senken.

Erkannt wird die Klingel nur, solange das Mikrofon läuft, also bei eingeschaltetem Aktivierungswort. Im Private Mode, während eines Anrufs und während der AKUDIKO selbst spricht, hört er sie nicht.

| Entität je AKUDIKO | Bedeutung |
|---|---|
| AKUDIKO Klingel | Ereignis `ring`, wenn dieser AKUDIKO die Klingel sicher erkannt hat, `unsure`, wenn es nur ähnlich klang; für eigene Automationen, z. B. eine Nachricht aufs Handy. Es kommt auch, wenn die Optionen mehr als einen AKUDIKO verlangen |
| AKUDIKO Klingel Muster | Was dieser AKUDIKO kennt, für die Integration |
| AKUDIKO Klingel Empfindlichkeit | Höher, wenn die Klingel überhört wird; niedriger, wenn er sie mit anderen Klängen verwechselt |
| AKUDIKO Klingelton | Ton ein- oder ausschalten |
| Klingelton Lautstaerke | Lautstärke des Tons, bei 0 % ist er aus |

### Datenschutz

Aufgenommen wird nur beim Anlernen: Das Gerät hält dabei die letzten sieben Sekunden im Arbeitsspeicher und behält davon nur das Klingeln. Die Aufnahme verlässt den AKUDIKO erst mit **JA**; sie liegt dann als `klingel-aufnahme.wav` in `/config/dodena_akudiko/`. Bei **NEIN** und beim Verlassen der Seite wird sie gelöscht. Was während des Klingelns gesprochen wurde, ist mit darauf, deshalb vorher **HÖREN**. Zum Erkennen merkt sich das Gerät nur, welche Tonhöhen wann und wie laut klingen, bei Gegenbeispielen ebenso. Dieses Muster liegt auch in Home Assistant, damit es die anderen bekommen; Gesprochenes lässt sich daraus nicht wiederherstellen. Die Kamerabilder gehen verschlüsselt von Home Assistant an die AKUDIKOs und werden nirgends gespeichert.

## 19. Kameras

Die Ansicht „Kamera“ zeigt das Livebild der Kameras aus Home Assistant. Die Kamera der Haustürklingel ist von selbst dabei.

1. In den AKUDIKO-Optionen **Kameras** öffnen und eine Kamera wählen.
2. Name auf dem Display (höchstens 12 Zeichen), AKUDIKOs und Ausschnitt festlegen. Für eine weitere Kamera die Option erneut öffnen.

Jeder AKUDIKO zeigt bis zu acht Kameras. Ohne gewählten AKUDIKO wird eine Kamera nirgends gezeigt.

| Bedienung | Wirkung |
|---|---|
| NÄCHSTE (unten links) | Nächste Kamera; das Feld links zeigt z. B. 1/2 |
| VOLLBILD (unten rechts) oder Tippen aufs Bild | Bild auf dem ganzen Display; erneutes Tippen führt zurück |
| WEITER | Nach ANGEHALTEN geht es weiter |
| NOCHMAL | Neuer Versuch nach KEIN BILD |
| „Hey Akudiko, zeige mir die Haustür“ | Öffnet die Kamera mit diesem Namen |

- Ein Kamerastrom wird nur gelesen, solange jemand die Ansicht geöffnet hat. Bis zum ersten Bild vergehen je nach Kamera einige Sekunden. Zwei Minuten ohne Berührung halten das Bild an.
- Das Bild wird bis zu viermal je Sekunde erneuert, je nach Kamera und WLAN auch seltener. Ton wird nicht übertragen, und nichts wird aufgezeichnet.
- Klingel, Alarm, Wecker, Anruf und Sprachdialog haben Vorrang.
- Im Night Mode ist das Bild rot.
- Jeder, der einen AKUDIKO erreicht, kann dessen Kameras sehen. Kameras aus Innenräumen deshalb nur mit Einverständnis der Bewohner freigeben.
- Die Bilder kommen verschlüsselt von Home Assistant; es gelten dieselben Bedingungen für das Netz wie in Abschnitt 17.

## 20. Energiedashboard

AKUDIKO beantwortet Fragen zu allem, was im Energiedashboard von Home Assistant eingerichtet ist. Zähler brauchen dafür weder einen Bereich noch eine Freigabe. Was dort später dazukommt, ist ohne weitere Einstellung abfragbar.

| Gesagt | Antwort |
|---|---|
| „Wie viel Strom haben wir heute verbraucht?“ | „Stromverbrauch heute bisher: 8,4 Kilowattstunden.“ |
| „Wie viel Gas haben wir letzte Woche verbraucht?“, „Wie viel Wasser haben wir im November verbraucht?“ | Verbrauch des Zeitraums |
| „Haben wir diese Woche mehr Strom verbraucht als letzte Woche?“, danach auch „Ist das mehr als letzte Woche?“ | Unterschied in Menge und Prozent. Ein laufender Zeitraum wird mit dem gleichen Teil des anderen verglichen |
| „Was hat der Strom diesen Monat gekostet?“ | Kosten, wenn im Dashboard ein Preis oder eine Kostenstatistik hinterlegt ist |
| „Was hat gestern am meisten verbraucht?“ | Die drei größten der dort eingetragenen Einzelgeräte |
| „Wie viel Strom hat die Waschmaschine gestern verbraucht?“ | Verbrauch eines Einzelgeräts |
| „Wie viel Strom brauchen wir gerade?“ | Leistung, wenn für alle Quellen ein Leistungssensor eingetragen ist, sonst der Verbrauch von heute |
| „Wie viel Solarstrom haben wir heute erzeugt?“, „Wie viel Strom haben wir gestern eingespeist?“ | Ertrag und Einspeisung; für heute und morgen auch die Vorhersage, falls eingerichtet |
| „Wie voll ist der Stromspeicher?“ | Geladen, entladen und Ladestand |

- Der Stromverbrauch wird wie im Dashboard berechnet: Netzbezug, Solarertrag und Entladung, abzüglich Einspeisung und Ladung.
- Diese Sätze versteht AKUDIKO ohne Sprachmodell, andere Formulierungen und Zeiträume mit ihm. Gerechnet wird immer in AKUDIKO.
- Die Statistik von Home Assistant entsteht stündlich. Die laufende Stunde fehlt deshalb noch.
- Kosten einzelner Geräte kennt das Dashboard nicht.
- Jeder an einem AKUDIKO kann fragen. Einzelgeräte in einem Privatquartier werden nur dort genannt, gesperrte Entitäten gar nicht; im Gesamtverbrauch sind sie enthalten.
- Abschalten lässt sich das in den AKUDIKO-Optionen unter **Energiedashboard**.

## 21. Zielerfassung

„Zielerfassung!“ oder „Auf Gefechtsstation!“ startet ein kleines Spiel. Es gibt es nur in den Designs `LCARS`, `LCARS VOY` und `LCARS LD`. Jede Mission bringt einen anderen Gegner, der stärker ist als der letzte. Sein Schiff dreht sich als 3D-Modell in einer Gitterkugel.

| Gesagt | Am Display | Wirkung |
|---|---|---|
| „Phaser, Feuer!“ | PHASER | Trifft bei guter Erfassung fast immer, richtet weniger an |
| „Torpedo, Feuer!“ | TORPEDO | Richtet viel an; die Zahl daneben ist der Vorrat. Kleine, wendige Schiffe weichen Torpedos meistens aus |
| „Schilde hoch!“, „Schilde runter!“ | SCHILDE | Fangen Treffer ab, schwächen aber die Phaser |
| „Ausweichen!“ | KURS | Der Gegner trifft in diesem Zug seltener, die Erfassung wird etwas schlechter |
| „Ziel scannen!“ | | Verbessert die Erfassung und nennt die Schwachstelle |
| „Frequenz höher!“, „Frequenz tiefer!“, „Frequenz modulieren!“ | nach oben oder unten wischen | Stellt die Zielerfassung ein, kostet keinen Zug |
| „Schildfrequenz ändern!“ | | Schwächt die nächsten Treffer des Gegners |
| „Weiter“, „Noch einmal“ | WEITER, NOCHMAL | Nächste Mission, nach einer Niederlage von vorn |
| „Rückzug!“ | ENDE oder zur Seite wischen | Beendet das Spiel |

**Freie Befehle.** Jeder andere Satz zum Gefecht gilt ebenfalls, zum Beispiel „Funkspruch: Ergebt euch!“, „Energie von den Schilden auf die Waffen!“ oder „Ziel auf den Antrieb!“. Das Sprachmodell deutet ihn, AKUDIKO begrenzt die Wirkung. Wer dieselbe Idee wiederholt, erreicht damit weniger.

**Den Gegner ansprechen.** „Klingonen, Schilde runter!“ gilt als Funkspruch, nicht als Befehl. Der Gegner darf ablehnen; ob er aufgibt, entscheidet AKUDIKO.

**Nachfragen.** „Wer ist der Gegner?“ oder „Status“ nennt Volk, Schiff, Energie, Schilde und Torpedos. Das kostet keinen Zug.

**Schilde.** Treffer gehen zuerst auf die Schilde, ein kleiner Teil kommt durch. AKUDIKO sagt danach den Stand an. Bei 0 % fallen sie aus und laden langsam wieder, solange sie unten sind. Der Bogen um die Kugel zeigt die Schilde des Gegners.

**Erfassung.** Unter der Kugel steht, wie gut das Ziel erfasst ist. Nebel, Ionensturm, Tarnung, Störsender und eigene Ausweichmanöver verschlechtern sie; bei schlechter Erfassung zerfällt das Bild. Ab der dritten Mission hängt sie auch von der Frequenz ab: Je näher die eigene an der des Gegners liegt, desto besser.

**Absicht des Gegners.** Die Flügel stehen meistens still. Fahren sie nach vorn, greift er an; legt er sie nach hinten an, will er fliehen. Hängt ein Flügel, ist das Schiff beschädigt und leichter zu treffen. Manche Völker täuschen einen Angriff nur vor.

**Völker.** Einige sind bekannt, andere erfindet das Sprachmodell samt Schiff. Erfundene Völker merkt sich AKUDIKO, bis zu 20 für den ganzen Haushalt, und auch, wie man zuletzt auseinandergegangen ist. Aus Gegnern können Freunde werden, die mit einem Torpedo aushelfen. Die Borg erscheinen selten und passen sich jeder Waffe an. Gegen sie zählt es als Erfolg, acht Züge durchzuhalten.

- Unsere Phaser sind orange, unsere Torpedos rot. Jedes Volk schießt in einer eigenen Farbe.
- Während des Spiels hört AKUDIKO nach jeder Antwort ohne Aktivierungswort weiter zu. Tippen auf die Mitte öffnet das Mikrofon ebenfalls. Andere Befehle wie „Licht an“ funktionieren weiter. Während das Mikrofon offen ist, steht das Schiff still.
- Das Sprachmodell erzählt, erfindet Missionen und schlägt vor, was der Gegner tut. Treffer, Sieg und Niederlage berechnet AKUDIKO selbst. Schalten kann das Sprachmodell dabei nichts. Ohne Sprachmodell oder wenn es zu langsam ist, gelten feste Regeln und Sätze.
- Der beste Punktestand wird je Person gespeichert; es zählt, wessen Beacon beim Start am nächsten ist.
- Alarm, Wecker, Klingel und Anruf beenden das Spiel sofort, ebenso drei Minuten ohne Befehl. Im Night Mode startet es nicht.
- Die Lautstärke der Effekte steht unter „AKUDIKO Gefecht Lautstaerke“.

## 22. Radio

AKUDIKO spielt Radiosender aus dem Internet. Die Sender kommen aus der Integration „Radio Browser“ von Home Assistant, sie muss eingerichtet sein.

### Sender auswählen

In den AKUDIKO-Optionen **Radio** öffnen:

| Feld | Bedeutung |
|---|---|
| Suchbegriffe | Angeboten werden die Sender, deren Name einen der Begriffe enthält. Mehrere mit Komma trennen, z. B. `SWR, Regenbogen`. Vorgabe ist `SWR` |
| Ausschließen | Sender mit einem dieser Begriffe werden weggelassen |
| Suchen in | „In der Nähe“ (100 km um den Standort von Home Assistant) oder das ganze Land |

Groß- und Kleinschreibung und Leerzeichen spielen keine Rolle. Vor dem Speichern zeigt AKUDIKO die gefundenen Sender. Gleiche Namen erscheinen nur einmal, höchstens 60 Sender insgesamt. Bei mehreren Begriffen lässt sich an jedem AKUDIKO unter **Über → MENÜ → RADIO** einer davon wählen; das gilt nach spätestens zehn Sekunden.

### Bedienung

| Am Display | Gesagt | Wirkung |
|---|---|---|
| START, STOPP oder Tippen auf die Mitte | „Radio an“, „Radio aus“ | Zuletzt gewählter Sender |
| | „Radio an, 15 Prozent“ | Zuletzt gewählter Sender in dieser Lautstärke |
| | „Spiele SWR3“, „SWR Kultur“ | Bestimmter Sender |
| WEITER, nach oben oder unten wischen | „Nächster Sender“, „Vorheriger Sender“ | Sender wechseln |
| LAUTER, LEISER | „Lauter“, „Radio auf 30 Prozent“ | Nur die Lautstärke des Radios |
| | „Welcher Sender läuft?“, „Welche Sender gibt es?“ | Gesprochene Antwort |

Zur Seite wischen wechselt die Ansicht, das Radio läuft weiter. Die Balken folgen dem Ton, links die tiefen und rechts die hohen Töne. Die Linie darunter zeigt alle Sender, der große Punkt den aktuellen.

In Home Assistant hat jeder AKUDIKO dafür den Player „Radio“ mit eigener Lautstärke. Bei 100 % ist das Radio so laut wie die Stimme von AKUDIKO.

Ist unter **Ausgabe über** ein anderer Lautsprecher gewählt (Abschnitt 6), spielt das Radio dort. Das Display zeigt statt der Laufzeit seinen Namen und daneben GESTOPPT, VERBINDE oder seine Lautstärke; die Balken bleiben flach.

### Was Vorrang hat

- **Wecker, gelber und roter Alarm** beenden das Radio. Läuft auf „Lautsprecher“ etwas länger als 20 Sekunden, beenden sie auch das.
- **Sprachdialog, Durchsagen, Erinnerungen, Signaltöne und Anrufe** schalten es nur kurz stumm, danach geht es weiter. Ein anderer Lautsprecher wird nur beim Sprachdialog leiser.
- Das Aktivierungswort bleibt bei laufendem Radio aktiv. Je lauter das Radio ist, desto näher muss man am AKUDIKO sprechen.
- **Haustürklingel:** Während das Radio läuft, erkennt dieser AKUDIKO den Klang der Klingel nicht. Andere AKUDIKOs erkennen ihn weiterhin. Spielt es auf einem anderen Lautsprecher, hört auch er weiter zu.

### Gut zu wissen

- Reißt ein Sender ab, startet ihn AKUDIKO von selbst wieder, höchstens fünfmal in zehn Minuten.
- RADIO BROWSER FEHLT bedeutet, dass die Integration nicht eingerichtet ist. Bei KEINE VERBINDUNG waren die Sender nicht abrufbar, oder in Home Assistant ist kein Land eingestellt; AKUDIKO versucht es alle fünf Minuten erneut.
- Home Assistant ruft den Sender ab und wandelt ihn für den AKUDIKO um. Radio Browser zählt dabei jeden Start eines Senders.
- Titel und Interpret werden nicht angezeigt.

## 23. Bus und Bahn

AKUDIKO nennt die nächste Verbindung mit Abfahrt, Haltestelle, Verspätung oder Ausfall, Ankunft, Reisezeit, Umstiegen und der Zeit zum Losgehen, sofern bekannt. Die Reisezeit zählt von der ersten Abfahrt bis zur Ankunft, ohne den Weg zur Haltestelle.

| Gesagt | Antwort |
|---|---|
| „Wann fährt der nächste Bus nach Neustadt?“ | Nächste Verbindung, die noch zu erreichen ist |
| „Und der danach?“ | Die folgende, bis zwei Minuten nach der letzten Antwort |
| „Wie lange dauert die Fahrt nach Neustadt?“ | Reisezeit, Umstiege und die nächste Abfahrt |
| „Wie lange dauert das?“ | Reisezeit der zuletzt genannten Verbindung |
| „Wann kommt der nächste Bus?“ | Fragt „Wohin möchtest du fahren?“, der Ort allein genügt als Antwort |
| „Wann fährt Annas Bus zur Schule?“ | Verbindung, die für Anna angelegt ist |
| „Wann muss Anna zur Schule los?“ | Zeit zum Losgehen zuerst |
| „Wann fährt der Bus von der Schule nach Hause?“ | Verbindung mit anderem Start |
| „Wann fährt morgen um 7 Uhr 30 ein Zug nach Ulm?“ | Verbindung ab dieser Zeit |

### Verbindungen aus DB Info

Die Verbindungen kommen aus der Integration [DB Info](https://github.com/EiS94/db_info). Was dort angelegt ist, z. B. „Anna → Schule“, ist ohne weitere Einstellung und ohne Freigabe der Sensoren abfragbar. Ohne Angabe zählt der Weg ab zuhause. Verbindungen, die bei einer Person unterwegs beginnen, nennt AKUDIKO nur, wenn nach dieser Person oder nach dem Heimweg gefragt wird. DB Info kennt nur die nächsten Verbindungen, für morgen also meist noch keine.

### Jedes andere Ziel

Ab Werk ausgeschaltet. In den AKUDIKO-Optionen unter **Bus und Bahn** „Auch jede andere Verbindung suchen“ einschalten. Dann sind auch Ziele und Starts möglich, die nicht in DB Info stehen: „Wann fährt der nächste Zug von Altstadt nach Stuttgart?“ Ohne Start gilt zuhause.

- Die Auskunft kommt von [Transitous](https://transitous.org), einem kostenlosen Dienst von Freiwilligen. Er ist nur für [nicht kommerzielle Nutzung](https://transitous.org/api/) gedacht. Die Fahrplandaten stammen aus [diesen Quellen](https://transitous.org/sources/).
- Transitous erhält Start, Ziel und Uhrzeit, bei Fahrten ab zuhause auch die Koordinaten der Zone „Zuhause“. Der Aufenthaltsort einer Person wird nie gesendet.
- AKUDIKO stellt höchstens 300 Anfragen am Tag.

Beides lässt sich dort getrennt abschalten.

## 24. Tagesbriefing

Auf Zuruf oder morgens von selbst erzählt AKUDIKO der Person neben ihm, was heute wichtig ist.

| Gesagt | Wirkung |
|---|---|
| „Tagesbriefing“, „Tagesbericht“, „Was steht heute an?“, „Gib mir einen Überblick über den Tag“ | Startet das Briefing, auch wenn der Anfang falsch verstanden wurde |
| „Briefing für Lukas“ | Erzählt vom Tag dieser Person: ausgefallene Stunden, Termine, Lernzeit, offene Aufgaben, Vokabeln und Prüfungen |
| „Fällt heute was aus?“, „Welche Stunden fallen morgen bei Lukas aus?“ | Nennt die ausgefallenen Schulstunden |

Persönliches hört nur, wessen Beacon dem AKUDIKO am nächsten ist. Ist dort niemand bekannt, kommen nur Datum, Wetter, Familienkalender und fällige Aufgaben. Vom Tag einer anderen Person hört nur, wer laut Optionen über sie informiert wird. Antippen des Displays beendet das Briefing.

| Inhalt | Quelle |
|---|---|
| Engpässe | Feste Regeln, siehe unten |
| Wetter und Warnungen | Wetterquelle und NINA (Abschnitte 10 und 12) |
| Termine | Familienkalender (Abschnitt 16) und die Kalender, die im Tagesbriefing bei der Person eingetragen sind |
| Zuständigkeiten | Freigegebene Dropdown-Helfer, deren Wert der Name der Person ist, z. B. „Mülldienst“ |
| Fällige Aufgaben | Freigegebene Aufgabenlisten, Einträge mit Datum bis heute |
| Nächste Verbindung | DB Info, wenn der Startpunkt die Person ist (Abschnitt 23) |
| Schule und Lernen | Für Kinder: ausgefallene Stunden, Lernzeit, offene Aufgaben, Vokabeln, Prüfungen heute und morgen aus MATHEMARCH |
| Andere Personen | Für Eltern: Termine und Prüfungen der Kinder, späterer Beginn oder früherer Schluss der Schule |

Punkte ohne Neuigkeiten entfallen.

### Einstellen

In den AKUDIKO-Optionen **Tagesbriefing** öffnen und die Person wählen. Es erscheinen alle, die einen Beacon haben.

- **Inhalt**, **Kalender dieser Person** und **Wird informiert über** lassen sich je Person festlegen. Ohne eigene Auswahl hören Captain und Nummer 1 von allen Kindern aus MATHEMARCH, die anderen von niemandem.
- **Termine der Kinder** kommen aus den Kalendern, die beim Kind eingetragen sind.
- Die hier eingetragenen Kalender liest AKUDIKO **ohne Autorisierungscode** vor. Was nur mit Code zu hören sein soll, gehört nicht hierher.
- **Morgens von selbst** ist ab Werk aus. Eingeschaltet, startet das Briefing einmal am Tag: nachdem der Wecker ausgeschaltet wurde, sonst in der eingestellten Zeit, sobald sich der Beacon der Person bewegt hat. Im Night Mode startet es nicht von selbst.

### Engpässe

Gibt es welche, nennt AKUDIKO sie zuerst, höchstens drei, nach Dringlichkeit:

1. Schwere amtliche Warnung
2. Eigene Verbindung in den nächsten drei Stunden fällt aus oder kommt mindestens zehn Minuten später
3. Termine überschneiden sich
4. Höchstens 15 Minuten zwischen zwei Terminen an verschiedenen Orten; dafür muss bei beiden ein Ort eingetragen sein
5. Prüfung morgen, und Aufgaben oder Lernzeit sind noch offen
6. Zwischen Schulschluss und 19 Uhr bleibt zu wenig Zeit für die Lernzeit
7. Ein eigener Termin liegt gleichzeitig mit dem eines Kindes

### Ausgefallene Schulstunden

AKUDIKO nimmt den Stundenplan, der in MATHEMARCH beim Kind ausgewählt ist, und erkennt selbst, woher er kommt:

| Kalender von | So erkennt AKUDIKO den Ausfall |
|---|---|
| WebUntis | Fragt die Integration direkt, auch wenn ihr Kalender ausgefallene Stunden ausblendet |
| Schulmanager Online, beide Integrationen aus HACS | Fragt die Integration direkt |
| Andere | Am Titel, z. B. „Entfall: Mathe“, „Mathe entfällt“, „Cancelled: Mathe“, „❌ Mathe“ |

Wird eine Stunde vertreten, gilt sie nicht als ausgefallen. Lässt sich ein Stundenplan nicht lesen, sagt das Briefing dazu nichts, auf die Frage danach nennt AKUDIKO das Problem.

## 25. Der Name AKUDIKO

AKUDIKO ist ein Kunstwort aus dem Griechischen: ακούω (akoúo, „hören“) und δεικ- (deik-, Wortstamm von „zeigen“).

## 26. Lizenz

Der Quellcode steht unter der [MIT-Lizenz](LICENSE). Nicht darunter fallen:

- die Töne (`esphome/akudiko/assets/*.wav`); ihre Rechte liegen bei den jeweiligen Inhabern
- die Schrift Antonio (SIL Open Font License, siehe `custom_components/dodena_akudiko/frontend/OFL.txt`)
- Fahrplandaten von Transitous (siehe Abschnitt 23)
