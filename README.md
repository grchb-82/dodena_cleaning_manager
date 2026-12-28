# DODENA KATHARCH

Version **0.3.0 – Nutzungsabhängige Reinigung**. Eigenständige Auftragsverwaltung für Home Assistant. Keine Cloud-Zugangsdaten und keine YAML-Helfer nötig.

## KATHARCH in der Home-Assistant-Seitenleiste

Nach Installation und Neustart von Home Assistant erscheint **DODENA KATHARCH** mit Roboter-Symbol in der Seitenleiste. Das native Panel ist über `/dodena-katharch` erreichbar; eine zusätzliche Lovelace-Ressource oder YAML-Konfiguration ist dafür nicht nötig. Es übernimmt die Sprache (Deutsch oder Englisch) und das helle bzw. dunkle Design von Home Assistant.

- **Übersicht:** Raumanzahl, wartende Aufträge, tatsächlich gerade gereinigte Räume, durch Türkontakte gesperrte Aufträge sowie laufende Sammelaufträge und Prüftermine.
- **Räume:** Raumstatus, Türfreigabe, Fälligkeit, letzte bestätigte Reinigung und Wartegründe. Administratoren können über die vorhandenen Dienste Reinigung anfordern, eine Sofortreinigung vormerken und wartende Anfragen stornieren. Sofortanforderung und Stornierung müssen bestätigt werden. Über **Türfreigabe und NFC** können Türkontakte und beide Tag-IDs direkt pro Raum gespeichert werden.
- **Karte:** Live- und gespeicherte Dreame-Karten mit eindeutig zugeordneten Raumstatusmarkern.
- **Reinigungsplanung:** die interaktive Zeitachse mit Raumdetails.
- **Wartung:** Roboterzustand, Wartungshinweise, Austauschbedarf und geschätzte Reinigungsmittelfüllstände, soweit Daten vorhanden sind.
- **Einstellungen:** Zugang zur Integrationsübersicht für Administratoren. Dort auf das Zahnrad neben dem Eintrag unter **Dienste** klicken, um den nativen Konfigurationsdialog zu öffnen, einschließlich **Türfreigabe je Raum** und **Nutzungsabhängige Reinigung je Raum**.

Das Panel verwendet die Daten des vorhandenen Reinigungsplanungssensors. Die Auftragsverwaltung und alle Sicherheitsfreigaben bleiben serverseitig. Auch eine über das Panel vorgemerkte Sofortreinigung startet nicht, solange ein erforderlicher Türkontakt keine offene Tür bestätigt. Wird der Planungssensor umbenannt, kann das Panel eine eindeutig erkannte Planung lesend anzeigen; für Aktionen die Integration neu laden.

### Aktualisierung auf KATHARCH 0.3.0

Vor dem Update ein Backup erstellen und laufende Aufträge möglichst abschließen. Die Integration nicht löschen: Die technische Domain `dodena_cleaning_manager`, Konfigurations- und Entitätsidentitäten sowie gespeicherte Aufträge bleiben erhalten. Nach dem Neustart den Browser neu laden und gegebenenfalls den Eintrag in der personalisierten HA-Seitenleiste einblenden.

## Nutzungsabhängige Reinigungsintervalle

Unter **DODENA KATHARCH → Einstellungen → Integration konfigurieren** das Zahnrad am Integrationseintrag öffnen und **Nutzungsabhängige Reinigung je Raum** auswählen. Den Raum wählen, optional mehrere PIR-Bewegungsmelder und/oder Radar-/Präsenzsensoren als Home-Assistant-Binärsensoren zuordnen und die Schwellen einstellen.

- **Maximalintervall:** das bisherige Reinigungsintervall (0–720 h, 0 deaktiviert die automatische Fälligkeit). Sind getrennte Saug-/Wischintervalle aktiv, gelten diese als jeweilige Maximalintervalle. Ohne geeignete Sensoren wird die Reinigung zeitabhängig fällig.
- **Nutzungsphasen bis Fälligkeit:** zunächst 100 Phasen; direkt aufeinanderfolgende PIR-Erkennungen innerhalb von 2 Minuten bzw. bei Radar-/Mischkonfiguration innerhalb von 5 Minuten zählen gemeinsam. Parallele Erkennungen verschiedener Sensoren zählen nicht mehrfach.
- **Radaranwesenheit bis Fälligkeit:** zunächst 720 Minuten; die beobachtete Anwesenheitsdauer aller Radarsensoren wird überlappungsfrei summiert. PIR-Sensoren tragen keine Anwesenheitsminuten bei.
- Sobald eines der beiden Nutzungskriterien oder das Maximalintervall erreicht ist, entsteht bei der regulären Viertelstundenprüfung ein normaler Reinigungsauftrag. Der tatsächliche Start hängt von Sammelregeln, Zeitfenstern, Türfreigaben und Roboterbereitschaft ab. Die bestehende Vorausschau kann einen Raum mit einem ohnehin freigegebenen Auftrag kombinieren.
- Nur vollständig beobachtete Phasen werden gutgeschrieben. Ein beim Start bereits aktiver Sensor muss erst inaktiv werden. Dauerhaft aktive Sensoren (PIR ab 30 Minuten, Radar ab 6 Stunden), nicht verfügbare Zustände, Beobachtungslücken und Roboterbewegungen zählen nicht. Bei fehlenden nutzbaren Sensoren gilt das Maximalintervall. Die Nutzungszähler werden persistent gespeichert und nur nach bestätigter Reinigung zurückgesetzt; bei getrennten Aufgaben ausschließlich für die bestätigte Reinigungsart. Es wird keine rückwirkende Sensorhistorie importiert.
- Unter **Räume** und **Reinigungsplanung** stehen der Nutzungsfortschritt, Sensorstatus und der maximale Fälligkeitstermin. Die Schwellen sind Startwerte, keine automatisch ermittelten Verschmutzungsgrenzen; pro Raum anhand des tatsächlichen Reinigungsbedarfs anpassen. Während einer Reinigung auf dem zugeordneten Roboter wird die Erfassung vorsorglich pausiert, damit Roboterbewegungen nicht als menschliche Nutzung eingehen.

## Lovelace-Reinigungsplanung

Die integrierte Karte `custom:dodena-cleaning-card` zeigt alle konfigurierten Räume auf einer gemeinsamen Zeitachse. Der zentrale Sensor **Reinigungsplanung** liefert die Daten unabhängig von der Sprache und den Entitäts-IDs einzelner Räume. Die Karte liest ausschließlich vorhandene HA-Zustände und sendet keine Reinigungsbefehle.

1. Version 0.3.0 installieren und Home Assistant neu starten.
2. In **Einstellungen → Dashboards → Menü (⋮) → Ressourcen** eine Ressource hinzufügen (bei Bedarf den erweiterten Modus im Benutzerprofil aktivieren). URL: `/dodena_cleaning_manager/dodena-cleaning-card.js?v=0.3.0-katharch`, Typ: **JavaScript-Modul**.
3. Das Dashboard bearbeiten und eine manuelle Karte mit folgendem YAML hinzufügen:

```yaml
type: custom:dodena-cleaning-card
title: Reinigungsplanung
past_hours: 72
future_hours: 48
sort: urgency
```

`past_hours` und `future_hours` steuern den sichtbaren Zeitraum (6–720 Stunden je Richtung). `sort: name` sortiert alphabetisch. Optional lässt sich mit `entity: sensor.<reinigungsplanung>` ein bestimmter Planungssensor auswählen; ohne diese Angabe werden alle verfügbaren DODENA-Planungssensoren automatisch erkannt. Die angezeigten Namen stammen aus der DODENA-Raumkonfiguration. Ein Klick auf einen Raum öffnet weitere Zeitinformationen, darunter separate Saug- und Wischtermine.

- Grün: reguläres Intervall; Rot: vergangene Zeit nach der Fälligkeit. Die blaue Linie markiert Jetzt, der weiße/dunkle Punkt die letzte bestätigte Reinigung, Gelb die Fälligkeit, Orange die früheste mögliche Sammelprüfung. Markierungen außerhalb des sichtbaren Bereichs werden am Rand gestrichelt dargestellt.
- Status und Intervall werden unabhängig angezeigt. Ein wartender Raum kann gleichzeitig überfällig sein. Ein aktiver Auftrag bezeichnet eine Reservierung, nicht zwingend eine physische Reinigung dieses Raums. Fehlende Zeitstempel werden nicht als erfolgreiche Reinigung interpretiert.
- Die Prognose ist keine verbindliche Buchung; Roboterverfügbarkeit und Sammelregeln können einen Start verschieben. Bei getrennten Intervallen zeigt der Balken das zuerst fällige Intervall; bei nutzungsabhängiger Fälligkeit zeigt das Raumdetail zusätzlich das zeitliche Maximalintervall. Bei fehlender Historie ist ein aktiviertes Intervall sofort fällig, ohne erfundenen Zeitstempel.
- Der Planungssensor veröffentlicht seine Live-Daten bei den regulären Statusaktualisierungen. Die umfangreichen Raumattribute werden nicht im Recorder aufgezeichnet. Die Jetzt-Linie und Überfälligkeit aktualisieren sich im Browser minütlich.
- `waiting_for_terminal_idle` wird als normale **Abschlussaktivität** angezeigt. Die Abschlussbuchung wartet weiterhin auf die bestehende sichere Freigabe. Die Mopptrocknung ist kein eigener Abschlussfehler. Der Sensor **Letzter historischer Reinigungsfehler** enthält mit `historical` und `current_failure` eine explizite Kennzeichnung.

Die Ressource wird über die offizielle HTTP-Static-Path-Schnittstelle bereitgestellt. Die Dashboard-Ressourcen werden nicht automatisch bearbeitet. Bei Aktualisierungen die Versionsangabe in der Ressourcen-URL ändern und den Browser neu laden. Falls die Karte nicht gefunden wird, zuerst den HA-Neustart, die Ressourcen-URL und den Planungssensor prüfen.

### Dreame-Live-Karte mit Fahrspur

Die folgende manuelle Karte lässt sich neben der Reinigungsplanung einfügen. Die Kamera-ID durch die eigene Live-Kamera ersetzen.

```yaml
type: picture-entity
entity: camera.robot_map
name: Reinigungsroute
show_state: false
```

In den Dreame-Integrationsoptionen unter **Versteckte Kartenobjekte** den Eintrag **Pfad** abwählen, falls er ausgewählt ist. Während einer Reinigung liefert die Kamera mit dem Suffix `_map` die aktuelle Karte. Die Kameras mit `_map_1` bis `_map_4` zeigen gespeicherte Grundrisse. Fahrspuren früherer Aufträge erscheinen im [Dreame-Reinigungsverlauf](https://dv.tasshack.com/de/guide/map-support/history).

## Reinigungsabschluss und Wiederanlauf

Nach einem HA-Neustart wartet der Abschlussabgleich bis Home Assistant vollständig gestartet ist und anschließend 90 Sekunden auf die Wiederherstellung der Telemetrie. Gespeicherte, bestätigte Segmentbefehle behalten ihre Nachweise; ein fehlender Startnachweis darf nur durch einen neuen eindeutigen Start oder ein passendes Abschlussereignis ergänzt werden. Frischer Verlauf, Karte und Reinigungszähler bleiben erforderlich. Verspätete explizite Segmentergebnisse werden auch bei bereits leerer aktiver Raumliste berücksichtigt. Aktuelle Roboter- oder Stationsfehler werden vom Unterbrechungsgrund des Verlaufs unterschieden.

Ein gemeldeter Moppwechsel erscheint als Stationsaktivität, auch wenn Home Assistant den Roboter als `idle` anzeigt. Wenn Dreame währenddessen noch den vorherigen Reinigungsmodus meldet, wird eine abweichende Segmentliste aus einem Start- oder Abschlussereignis ohne negative Raumdaten oder widersprüchliches früheres Abschlussereignis nicht als anderer Reinigungsauftrag gewertet. Eine erfolgreiche Buchung erfordert weiterhin die eindeutigen Abschlussdaten. Nach einem passenden Start und einem neuen Reinigungszähler wartet der Manager auf den Verlauf. Fehlen dort eindeutige Ergebnisse für einzelne Räume, bleiben die betreffenden Räume bis zu passenden Abschlussdaten oder einer manuellen Auflösung reserviert.

Für Aufträge ohne einen solchen Abschlussnachweis setzt die automatische Freigabe mindestens fünf Minuten fortlaufende sichere Dock-Beobachtung und ein Auftragsalter von mindestens 15 Minuten voraus. Zehn Minuten ohne Fortschritt bei der Abschlussprüfung oder in derselben Moppwechselphase können zu einer Warnung führen. Unterbrochene Tankbeobachtungen werden nicht als Kalibrierung verwendet.

## Raumlernen und Ressourcen (v0.1.20)

Unter dem Raumstatus der Cleaning-Plan-Karte erscheinen die gelernte Reinigungsfläche und die geschätzte Reinigungsdauer. Beim Aufklappen stehen die hinterlegte Fläche, getrennte Dauern nach Reinigungsmodus, Stichprobenzahl und letzter Lernzeitpunkt. Solange keine geeignete Stichprobe vorliegt, erscheint „Lernphase“. Die hinterlegte Fläche wird nicht überschrieben.

Das Lernmodell speichert bis zu zwölf aktuelle Messungen je Kombination aus Roboter, Karte, Segment, Reinigungsmodus und konfiguriertem Profil. Es nutzt den Median. Eindeutige erfolgreiche Einzelraumhistorien können auch dann eine Flächenmessung liefern, wenn die Reinigungsdauer oder der übernommene Modus nicht verfügbar ist. Die Dauer wird nur bei passendem Modus und Profil angezeigt. Sammelaufträge nutzen getrennte Flächen- und Zeitzähler. Eindeutige Flächenmessungen bleiben bei fehlender Zeitmessung nutzbar. Unklare Grenzwerte werden nicht auf Räume verteilt; unverfälschte Teilmessungen bleiben bei Abgleich mit der Gesamthistorie verwendbar. Bei mehreren bestätigten, vergleichbaren Ein-Durchgang-Aufträgen können zusätzliche Flächenschätzungen entstehen. Nur ausreichend bestimmte und konsistente Gleichungssysteme werden verwendet. Schätzungen werden mit ≈ angezeigt, ersetzen weder Messungen noch hinterlegte Flächen und werden nicht als Gewichte der Wasserverbrauchskalibrierung eingesetzt. Die Dauer ist eine Schätzung aus den Dreame-Reinigungszählern, keine Stoppuhrmessung. Beobachtete Boden- und Stationsphasen sind separat im Attribut `observed_phases` der Reinigungsplanung verfügbar. Je nach Telemetrie kann die Lernphase länger dauern. Gelernte Flächen dienen als Gewichte bei der Ressourcenschätzung; bekannte konfigurierte Flächen bleiben ein Ersatzwert.

Exakte Dreame-Auftragsereignisse, frischer Reinigungsverlauf und Reinigungszähler werden gemeinsam ausgewertet. Aktives Waschen und Wasser-Nachfüllen an der Station sind keine Abschlussphasen. Bestätigtes Trocknen an der angedockten Station blockiert den Abschluss nicht. Die Raumdetails zeigen bei verworfenen Beobachtungen einen Lernhinweis.

Bei außerhalb von DODENA gestarteten Einzelraumreinigungen kann die Reinigungsfläche passiv gelernt werden, wenn Start, Raum, Karte und erfolgreicher Verlauf vollständig beobachtet und eindeutig zugeordnet werden. Externe Messungen werden als eigene Quelle gespeichert, nur bei übernommenen Wiederholungen als Ersatzfläche angezeigt und nicht als Zeit- oder Wasserverbrauchskalibrierung verwendet. Sie ändern weder Reinigungsintervalle noch die DODENA-Warteliste. Ein Neustart unterbricht die passive Beobachtung.

### Drei Reinigungsmittel

In **Ressourcen und Wartung je Roboter → Verbrauchserfassung und Tankkapazitäten** für A, B und C jeweils Bezeichnung, nutzbare Kapazität in Litern (z. B. 0,25 = 250 ml) und Warnschwelle eintragen. 0 deaktiviert die separate Schätzung des Behälters. Die festen Dosierkanäle für Bodenreinigung und Moppwäsche können konfiguriert werden; in den Raumeinstellungen kann die Bodendosierung überschrieben werden. „Unbekannt“ verhindert eine unbelegte Zuordnung. „Raum“ bei Moppwäsche ist nur dann auswertbar, wenn alle beteiligten Wischräume denselben Kanal verwenden.

Es gibt keine verifizierte automatische Dosierkanal-Erkennung für alle Dreame-Modelle. Die Kanalzuordnung nur einstellen, wenn die tatsächliche feste Dosierung bekannt ist. Ein Moppbuchstabe beweist keinen Reinigungsmittelkanal. Bei wechselnder oder unklarer Dosierung, fehlender Beobachtung und externen Aufträgen kann die Schätzung unbekannt werden. Die drei Behälter werden unabhängig gelernt. Unter NFC-Wartung je Behälter einen Tag für vollständiges Auffüllen und optional einen separaten Tag für vollständig leer und anschließend vollständig aufgefüllt konfigurieren. Nur ein bestätigter vollständiger Leer-bis-voll-Zyklus liefert einen Kalibrierungspunkt. Die Karte zeigt die Schätzungen; Details stehen in den Attributen der bestehenden Ressourcenwarnung und Reinigungsplanung.

### Wartung und NFC-Buchung an Home Inventory

Individuelle Warnschwellen für Hauptbürste, Seitenbürste, Filter und Staubbeutel konfigurieren. Die Karte zeigt Austauschbedarf bzw. Prüfhinweise aus den vorhandenen Ressourcenwarnungen. Für jedes Ersatzteil einen eindeutigen NFC-Tag zuordnen und optional die Inventory-Ereignisse aktivieren. Nur bestätigte NFC-Wartung löst ein Ereignis aus, keine Warnung und kein Gerätebutton. Für Teile wird die Menge 1 übergeben; bei Reinigungsmittel-Nachfüllung muss die tatsächliche Menge separat bestimmt werden.

Eine Home-Assistant-Automation kann das Ereignis `dodena_cleaning_manager_maintenance_confirmed` als Auslöser verwenden und den passenden Artikel in [DODENA Home Inventory](https://github.com/grchb-82/dodena_home_inventory) verbuchen. Beispiel (Roboter und Artikelnummer durch die eigenen Werte ersetzen):

```yaml
alias: Hauptbürste ausbuchen
triggers:
  - trigger: event
    event_type: dodena_cleaning_manager_maintenance_confirmed
    event_data:
      robot: vacuum.example
      consumable: main_brush
      action: replacement
actions:
  - action: dodena_home_inventory.consume
    data:
      article_number: ART-000001
      quantity: "{{ trigger.event.data.quantity }}"
      event_key: "{{ trigger.event.data.event_key }}"
mode: queued
```

Für `side_brush`, `filter` und `dust_bag` entsprechend eigene Artikel zuordnen. Optional den Lagerort anhand der Home-Inventory-Konfiguration angeben. Pro physischem Austausch nur einen Buchungsweg verwenden; keine zusätzliche Ausbuchung direkt beim rohen `tag_scanned`-Ereignis. Die Wartung wird vor dem Ereignis gespeichert. Mehrfachscans innerhalb von 30 Sekunden werden unterdrückt; die eindeutige `event_key` ermöglicht eine idempotente Inventory-Buchung desselben Ereignisses. Die HA-Ereignisschnittstelle ist keine persistente Zustellwarteschlange: Bei Ausfall des Empfängers oder fehlgeschlagener Automation die Lagerbuchung prüfen und ggf. mit demselben gespeicherten Buchungsschlüssel wiederholen. Die Integrationen haben keine gegenseitige Installationspflicht.

## Priorisierte Einzelraumreinigung und Moppgruppen

- **Raum jetzt reinigen** gilt auch bei deaktiviertem automatischem Sammelversand. Der Auftrag bleibt über Neustarts erhalten und wird außerhalb regulärer Prüftermine weiterverarbeitet. Wiederholte Tastendrücke erzeugen keine parallelen Aufträge. Der Binärsensor „Sofortreinigung vorgemerkt“ und die Wartelistenattribute `immediate_rooms` und `immediate_count` zeigen die Anforderung.
- Scheitert die Vorbereitung eines Sofortauftrags nachweislich vor dem eigentlichen Reinigungsbefehl (z. B. bei fehlender Dreame-Raumentität), bleibt der Auftrag mit **Sofortauftrag: Startfehler** und der Ursache vorgemerkt. Er beansprucht den Roboter nicht weiter. Nach Korrektur der Einstellungen den Auftrag über **Jetzt reinigen** oder einen erneuten Scan des priorisierten NFC-Tags freigeben. Der ursprüngliche Auftrag, seine Warteposition und sein Profil bleiben erhalten. Mehrfachscans eines bereits freigegebenen Auftrags werden zusammengefasst. Ist die Vorbereitung weiterhin nicht möglich, bleibt der Auftrag erneut mit Startfehler vorgemerkt; automatische Prüfungen lösen keine weiteren Vorbereitungsversuche aus. Über **Auftrag stornieren** lässt sich der Auftrag löschen. Einen bereits gespeicherten inkompatiblen Einmalauftrag zuerst stornieren und mit korrigiertem Profil neu anlegen. Ein unklarer Befehlsversand bleibt dagegen reserviert.
- Eine laufende DODENA- oder extern gestartete Reinigung wird nicht unterbrochen. Der priorisierte Auftrag wartet auf ihren Abschluss sowie die sichere Roboterbereitschaft und die Türfreigabe. Freigegebene priorisierte Aufträge werden je Roboter in Anforderungsreihenfolge bearbeitet.
- Unter **Konfigurieren → Räume verwalten** bei den Raumeinstellungen „Raum als Toilette kennzeichnen“ aktivieren. Bei aktiviertem automatischem Dreame-Moppwechsel bleibt jede Moppart in einem eigenen Auftrag. Toiletten werden innerhalb ihres Auftrags zuletzt eingeplant. Die Moppart wird aus der Dreame-Zuordnung für den Raum auf der aktiven Karte gelesen.
- Bei Bedarf wird die vollständige Dreame-Kartenreihenfolge vor dem Start gespeichert, geschrieben und verifiziert. Nach dem Auftrag wird die ursprüngliche Reihenfolge auf derselben Karte wiederhergestellt, sofern keine abweichende externe Änderung erkennbar ist. Fehlende Zuordnungen oder eine nicht bestätigte Reihenfolge verhindern den Sammelstart. Eine ausstehende Wiederherstellung kann den Roboter bis zur erneuten Auswahl der ursprünglichen Karte blockieren. DODENA erzwingt keine zusätzliche Moppwäsche; tatsächliche Wäsche und physische Reihenfolge hängen von Dreame ab.

## Sichere Wiederherstellung ungeklärter Sammelaufträge

- Eine vollständige, passende Segmentliste muss zu Beginn beobachtet werden, sofern nicht ein eindeutiger späterer Verlauf oder ein passendes Abschlussereignis den Auftrag bestätigt. Abweichende Segmentmeldungen während eines ausdrücklich erkannten Moppwechsels werden zunächst zurückgestellt. Danach dürfen aktive Segmentlisten kleiner werden. Fehlende Segmente beweisen keine Reinigung; Ergebnisse aus Teillisten werden nicht als positiver Nachweis übernommen. Fremde Segmente und widersprüchliche Abschlussdaten bleiben Fehler. Blockierte Raum-IDs werden sowohl als Ganzzahlen als auch als numerische Zeichenketten akzeptiert; doppelte IDs werden abgewiesen.
- Wenn ein gesendeter oder ungewisser Auftrag nicht abschließend zugeordnet werden kann, wird er nach mindestens 15 Minuten seit Versand/Reservierung und mindestens fünf Minuten wiederholt bestätigter Stationsruhe ohne Fortschritt der Abschlussdaten freigegeben. Ist ein beobachteter Lauf mit neuem Reinigungszähler bereits zur Prüfung verspäteter Abschlussdaten vorgemerkt, bleibt er reserviert. Zur automatischen Freigabe sind `docked`, `task_status=completed`, eine gültige Karte, ein gültiger Reinigungszähler, verfügbare Historie, kein Roboterfehler, keine Moppwäsche, kein Moppwechsel, keine Staubentleerung und alle relevanten Dreame-Aktivitätsflags ausdrücklich `false` erforderlich. Trocknung der Station allein ist zulässig. Karten-/Zählerwechsel, Beobachtungslücken über 90 Sekunden, widersprüchliche Daten oder Neustarts beginnen die Ruheprüfung neu. Diese Freigabe ist ausschließlich aus lokalen HA-Zuständen abgeleitet, keine direkte physische Messung.
- Bereits bestätigte Raumergebnisse bleiben verbucht. Alle übrigen Räume werden als **Abschluss nicht nachweisbar** (`completion_unconfirmed`, Quelle `recovery`) mit ursprünglichem Auftrag und bisheriger Wartezeit zurückgestellt. Sie erhalten die konfigurierte Wiederholungswartezeit (Standard 120 Minuten). Die Freigabe erzeugt keinen Reinigungsbefehl und keinen falschen Erfolgszeitstempel. Andere wartende Räume werden bei der nächsten regulären Viertelstundenprüfung nach den normalen Versandregeln berücksichtigt. Unklare Verbrauchszyklen werden von der Kalibrierung ausgeschlossen; ältere Lernstichproben und Wartungshistorien werden nicht gelöscht.
- Bei fehlender eindeutiger Stations- oder Aufgabeninformation bleibt der Roboter reserviert. In diesem Fall ist weiterhin eine manuelle Auflösung nach Prüfung des tatsächlichen Zustands möglich. Wiederholte unbestätigte Aufträge können erneute Reinigungen verursachen; bei anhaltenden Problemen die automatische Steuerung ausschalten und Diagnose prüfen.
- Am zentralen Gerät zeigt der zusätzliche Sensor **Ungeklärte Räume** die zur Prüfung reservierten Räume. Die Zustände „Laufende Räume“ und „Laufende Sammelaufträge“ zählen diese nicht mehr als laufend; gesendete/vorbereitete Aufträge können auch auf Bestätigung warten. `review_rooms` und `review_count` stehen in der Warteliste, `reserved_rooms`/`reserved_count` umfassen alle Reservierungen. `batches` enthält weiterhin die vollständigen Reservierungen. Der raumbezogene Binärsensor „Auftrag läuft“ bleibt ein Reservierungsindikator und ist kein physischer Bewegungssensor. Automationen, die eine Reservierung anhand der zentralen Anzahl prüfen, müssen `reserved_count` verwenden.
- Bei blockierter Warteliste wird eine HA-Benachrichtigung je ungeklärtem Sammelauftrag angelegt und bei automatischer Wiederherstellung aktualisiert. Der Sensor „Letzter Abschlussfehler“ enthält die technische Ursache, die tatsächlich beobachteten abweichenden Segmente (wenn erfasst) und nach Wiederherstellung `recovered` sowie `original_code`.
- **Diagnosedaten herunterladen:** Einstellungen → Geräte & Dienste → DODENA KATHARCH → Menü des Integrationseintrags → Diagnosedaten herunterladen. Die kompakte native Diagnose enthält ausgewählte Robotersignale, Segmentzuordnung, Abschlussnachweise, Stationsruhe und die fünf jüngsten Historieneinträge je Roboter. Sie enthält keine Kartengrafiken, Netzwerkinformationen, NFC-IDs oder Raum-/Roboterentitätsnamen.

## Reinigungsprognosen je Raum

Neue Zeitstempelsensoren zeigen **Nächste Reinigung fällig**, **Nächstes Saugen fällig**, **Nächstes Wischen fällig** und **Frühester möglicher Reinigungsstart**. Hinzu kommen Zeit bis Fälligkeit und Intervallüberschreitung in Stunden. Positive separate Intervalle haben Vorrang. Bei einem noch nie bestätigt gereinigten Raum ist die Fälligkeit sofort gegeben; ein künstlicher historischer Zeitstempel wird nicht erzeugt. Die Sensorattribute erläutern diesen Fall. Deaktivierte Intervalle ergeben keinen Fälligkeitstermin. Die Startprognose berücksichtigt Zeitfenster, Wiederholungswartezeiten und die nächste reguläre Viertelstundenprüfung; sie ist keine Zusage eines tatsächlichen Starts.

## Ressourcen und Wartung je Roboter

Unter **Konfigurieren → Ressourcen und Wartung je Roboter** den Roboter auswählen, dann **Verbrauchserfassung und Tankkapazitäten** öffnen und das Ressourcenmanagement aktivieren. Nach dem Neuladen erscheint ein eigenes Gerät, z. B. „Herbert – DODENA Resources“. NFC, automatische Nachfüllannahme, Benachrichtigungen und Hersteller-Reset sind separat optional und anfangs ausgeschaltet.

- Nutzbare Frischwasser-, Schmutzwasser- und Reinigungsmittelkapazität in Litern eingeben. 0 bedeutet unbekannt. Für einen Matrix10 Ultra können 5,5 l und 4 l nominale Startwerte sein; das tatsächlich nutzbare Volumen bis zur Warnung kann kleiner sein.
- Erstmalig die vollständige Frischwasserbefüllung bzw. Schmutzwasserentleerung bestätigen. Dasselbe gilt für neue Beutel und vollständig aufgefülltes Reinigungsmittel. Vorher ist der aktuelle Bestand unbekannt. Vor dem ersten geeigneten vollständigen Lernzyklus sind auch Verbrauchsprognosen unbekannt.
- Wasserlernen verwendet gewichtete Wischfläche und beobachtete Moppwäschen; der konfigurierbare Moppwaschfaktor ist eine Arbeitslastgewichtung, keine Literangabe. Die Stationsphase `clean_add_water` zählt zur laufenden Moppwäsche. Der Zustand `learning_status` in den Ressourcen-Sensorattributen unterscheidet fehlende Tankkapazität, fehlende Befüllungsbestätigung, unvollständigen Lernzyklus, unterbrochene Beobachtung und abgeschlossene Kalibrierung. Die Wischfeuchtigkeit beeinflusst die Gewichtung (16 = neutral). Gemischte Aufträge benötigen belastbare Raumflächengewichte und bestätigte Raumergebnisse. Ohne eindeutige Aufteilung erfolgt keine Verbrauchskalibrierung.
- Nur korrelierte DODENA-Aufträge zählen. Stationstätigkeit außerhalb der Auftragsbeobachtung und externe Reinigungen werden nicht zugerechnet. Neustarts oder unvollständige Beobachtungen können einen Lernzyklus ungültig machen. Frühzeitiges Auffüllen beginnt einen neuen Zyklus, liefert aber keinen vollständigen Kalibrierungspunkt.
- „Frischwasser vollständig aufgefüllt“ setzt den geschätzten Bestand auf voll; „Schmutzwasser vollständig entleert“ setzt ihn auf leer. „Kompletter Wasserwechsel“ kombiniert beides. Die getrennten Bestätigungen für **vollen Schmutzwassertank entleert** und **vollen Staubbeutel gewechselt** sind nur für tatsächliche Vollzustände gedacht. Dreames `not_installed_or_full` und `check` werden nicht automatisch als voll gewertet.
- Optionale automatische Nachfüllannahme erkennt das Ende einer beobachteten Frischwasserwarnung. Das ist eine Nutzerannahme, kein gemessener Vollstand. Bei Teilbefüllungen die Option ausgeschaltet lassen. Manuelle/NFC-Bestätigung ist jederzeit möglich; Doppelbestätigungen werden unterdrückt.
- Hersteller-Restlebensdauer (Prozent/Stunden) ist von Schätzungen getrennt. Nur identifizierte Dreame-Quellen werden als solche angezeigt. Austauschprognosen benötigen einen beobachteten fallenden Zählerverlauf. Wartungszeitpunkte, Wechselanzahl, Durchschnittsintervalle und jüngste Ereignisse werden gespeichert.
- Warnungen und Schätzungen sperren keine Reinigung. Die Hardware-Schutzfunktionen von Dreame bleiben maßgeblich. Eine Warnschwelle von 0 deaktiviert die rechnerische Prozentschwelle, nicht die Herstellermeldungen.

### Verbrauchserfassung und Home Inventory

KATHARCH erfasst Verbrauch und Wartung und meldet Wartungsbedarf. Preise, Kosten und Lagerbestände werden in Home Inventory verwaltet. Die optionale NFC-Ereignisschnittstelle wird unten beschrieben. Beim Upgrade von 0.1.14 werden alte Preisfelder, gespeicherte Kostenwerte und die drei zugehörigen Sensoren entfernt. Wartungszeitpunkte, Wechselanzahl, Lernzyklen und NFC-Zuordnungen bleiben erhalten. Historische Recorder-Daten werden nicht aktiv gelöscht.

### NFC-Wartung

1. NFC-Tags in der HA-Companion-App registrieren/beschreiben (HA-Tag-Verwaltung).
2. Die registrierte **Tag-ID** kopieren, nicht die Chip-Seriennummer.
3. Unter **Konfigurieren → Ressourcen und Wartung je Roboter → NFC-Wartung** die IDs den gewünschten Aktionen zuordnen und NFC aktivieren. Leere Felder deaktivieren die Zuordnung; dieselbe ID darf nicht mehreren Aktionen oder Robotern zugeordnet sein.
4. Nach tatsächlicher Wartung den Tag mit der Companion-App scannen. Der Empfang des HA-Ereignisses `tag_scanned` löst die gleiche lokale Wartungsbestätigung wie der Gerätebutton aus. Optional erlaubte Scanner-Geräte-IDs beschränken die Zuordnung, sind aber keine zusätzliche Zugriffskontrolle.

Hersteller-Reset nur einschalten, wenn ausdrücklich gewünscht. Ein bestätigter Wartungsvorgang wird zuerst persistent gespeichert; erst danach darf bei einem eindeutig identifizierten, verfügbaren und ruhenden Roboter eine unterstützte Dreame-Reset-Aktion angefordert werden. Staubbeutel und Wasser erhalten keinen erfundenen Dreame-Reset. Die tatsächlichen Herstellerzähler bleiben die maßgebliche Rückmeldung. Bei einem Fehler wird der lokale Wartungsvorgang nicht rückgängig gemacht.

Die Buttons für Wartung und Lernmodell sind auf dem Ressourcengerät verfügbar. Lernmodell zurücksetzen verwirft die Kalibrierung, ohne eine physische Wartung vorzutäuschen. Alle Liter- und Füllstandsangaben des Lernmodells sind Schätzungen. Herstellerwerte und reale Warnungen sind maßgeblich. Weitere Informationen in den Sensorattributen (Quelle, Anzahl Lernzyklen, Beobachtungsabdeckung, Status).

## Raumauswahl im Automationseditor

Bei **Raum jetzt reinigen** und **Wartenden Auftrag stornieren** kann direkt ein HA-Bereich (`area`) oder ein DODENA-Raumgerät (`device`) gewählt werden. Dazu muss das von DODENA angelegte Raumgerät dem gewünschten HA-Bereich zugeordnet sein. Der Bereich darf genau ein DODENA-Raumgerät enthalten; bei Mehrdeutigkeit oder einem Raum ohne HA-Bereich das konkrete Raumgerät wählen. Das zentrale Verwaltungsgerät und fremde oder deaktivierte Geräte sind keine gültigen Raumziele. Es werden ausschließlich die aktuellen Registry-Identitäten verwendet; keine Namensähnlichkeit oder Dreame-Segment-ID.

**Reinigung anfordern** akzeptiert eine Mehrfachauswahl `areas` oder `devices`. Alle Ziele werden gemeinsam validiert und in einer persistenten Mutation eingereiht. Wenn eine Auswahl oder ein Profil für einen Raum ungültig ist, wird keine Teilanforderung gespeichert. Es wird nicht sofort gereinigt. Bei Sofortreinigung bleibt die Auswahl bewusst auf einen Raum begrenzt. Bestehende YAML-Automationen mit `room: kuche` sind weiterhin möglich. Immer nur eine Auswahlmethode angeben.

```yaml
action: dodena_cleaning_manager.clean_room_now
data:
  area: kuche  # tatsächliche HA-Bereichs-ID, am besten per Picker auswählen
```

```yaml
action: dodena_cleaning_manager.request_cleaning
data:
  areas:
    - kuche
    - esszimmer
  suction_level: turbo
  cleaning_times: 2
```

Die Beispiel-Bereichs-IDs müssen der tatsächlichen HA-Registry entsprechen. Die beiden Profilfelder im zweiten Beispiel sind optional und setzen explizite Normalwerte in beiden Räumen voraus. Alternativ ist das vorhandene `profile`-Objekt erlaubt, jedoch nicht gemeinsam mit einzelnen Profilfeldern. Die statischen HA-Aktionsselektoren bieten generische Dreame-Optionen an; die tatsächliche Modell-/Modusunterstützung wird bei der Profilvorbereitung geprüft. Nicht ausgewählte Felder übernehmen das normale Raumprofil.

## Wartelistenübersicht

Am zentralen DODENA-Gerät stehen zusätzlich **Wartende Räume** und **Laufende Räume** zur Verfügung. Die Zustände zeigen die Raumnamen direkt an; bei langen Listen enthalten die Attribute alle Namen und die Anzahl. Laufend bedeutet reserviert oder noch nicht aufgelöst, nicht zwingend dass sich der Roboter physisch gerade in diesem Raum befindet. Ein bereits verbuchter Teilraum wird aus der laufenden Raumliste entfernt, obwohl seine Batch-Reservierung noch bestehen kann.

Der Sensor **Offene Reinigungsaufträge** enthält `rooms` und `running_rooms`. Je wartendem Raum sind u. a. `status`, `status_message`, `blockers`, `blocker_messages`, `assignment_status`, `priority`, `waiting_since`, `automatic_batch_eligible`, `manual_batch_eligible`, `earliest_scheduled_check` und ggf. `last_start_error` verfügbar. Der letzte Fehler ist eine historische Meldung, keine dauerhafte Sperre. `eligible_count` zählt momentan zeitlich und nach den bekannten Startbedingungen freigegebene automatische Anforderungen. Das ist keine Garantie für einen Start: Sammelschwellen, Profilprüfung und physische Geräteverfügbarkeit können die Reinigung verzögern. `earliest_scheduled_check` ist der nächste zeitlich mögliche Viertelstundentermin innerhalb eines rund achttägigen Suchhorizonts ab jetzt oder der Wiederholungsfreigabe. Unbekannte oder nicht passende Zeitfenster ergeben keinen Termin. Keine zusätzliche Geräteabfrage oder Änderung der Versandlogik durch die Übersicht.

Optionale native Markdown-Karte (Entitäts-ID ggf. anpassen):

```yaml
type: markdown
title: DODENA Reinigungsübersicht
content: |-
  {% set e = 'sensor.dodena_cleaning_manager_offene_reinigungsauftrage' %}
  {% set waiting = state_attr(e, 'rooms') or {} %}
  {% set running = state_attr(e, 'running_rooms') or {} %}
  {% set review = state_attr(e, 'review_rooms') or {} %}
  {% if states(e) in ['unknown', 'unavailable'] %}
  Warteliste nicht verfügbar.
  {% else %}
  **Wartend: {{ waiting | count }}** · **Laufend: {{ running | count }}** · **Ungeklärt: {{ review | count }}**

  {% for key, room in waiting.items() %}
  {% set since = as_datetime(room.get('waiting_since'), none) %}
  {% set next = as_datetime(room.get('earliest_scheduled_check'), none) %}
  - **{{ room.name | default(key) }}** — {{ room.get('status_message', 'Wartend') }}
    {% if since %}Wartet seit {{ relative_time(since) }}.{% endif %}
    {% if next %}Zeitlich möglicher Sammeltermin: {{ as_local(next).strftime('%d.%m. %H:%M') }}.{% endif %}
    {% if room.get('last_start_error') %}Letzter Startversuch: {{ room.last_start_error.message }}{% endif %}
  {% else %}
  Keine wartenden Räume.
  {% endfor %}

  **Laufende Räume**
  {% for key, room in running.items() %}
  - {{ room.name | default(key) }} — {{ room.status_message }}
  {% else %}
  Keine laufenden Räume.
  {% endfor %}

  **Ungeklärte Räume**
  {% for key, room in review.items() %}
  - {{ room.name | default(key) }} — {{ room.status_message }}
  {% else %}
  Keine ungeklärten Räume.
  {% endfor %}
  {% endif %}
```

## Raumzeitfenster und Wiederholungen

Einstellungen → Geräte & Dienste → DODENA KATHARCH → Konfigurieren → **Raumzeitfenster und Wiederholungen** → Raum auswählen.

| Einstellung | Standard | Bedeutung |
|---|---|---|
| Zeitfenster berücksichtigen | Aus | Aus = keine individuelle zeitliche Einschränkung (24 h, sofern Roboterfenster offen) |
| Zeitplan | täglich 08:00–22:00 | Mehrere Zeitbereiche pro Tag und Wochentagsregeln |
| Frühere Zeitfenster-Ausnahme (Altoption) | Aus | Hat seit 0.1.17 keine Wirkung auf die Einzelraum-Sofortaktion |
| Wartezeit nach Fehlversuch | 120 min | 0 = aus; 1–10.080 Minuten |
| Benachrichtigung nach Fehlversuchen | 0 | 0 = aus; 1–100 aufeinanderfolgende Fehler |

Der Zeitplan wird in einem mehrzeiligen Eingabefeld gepflegt. Beispiel:

```text
täglich 08:00-12:00, 14:00-21:00
sa 10:00-18:00
so aus
```

Erlaubt sind `täglich` bzw. `daily` und `mo`, `di`, `mi`, `do`, `fr`, `sa`, `so` bzw. `mon`, `tue`, `wed`, `thu`, `fri`, `sat`, `sun`. Pro Zeile steht ein Tag oder die tägliche Grundregel. Ein Wochentag überschreibt die Grundregel, `aus`/`off` sperrt seine eigenen Startfenster. Ohne tägliche Grundregel sind nicht aufgeführte Wochentage gesperrt. Ein Übernachtfenster wie `fr 22:00-02:00` beginnt am Freitag und reicht bis Samstag 02:00, auch wenn am Samstag keine eigenen Fenster geöffnet sind. Beginn inklusive, Ende exklusiv; gleiche Zeiten sind unzulässig. Mehrere Bereiche werden durch Kommas getrennt. Es gilt die HA-Zeitzone.

Fällige Räume werden auch außerhalb ihrer Fenster in die Warteliste aufgenommen. Gesperrte Räume zählen nicht zu den ausführbaren Räumen und werden nicht vorgezogen. Der Roboter darf nur starten, wenn sowohl sein Fenster als auch alle beteiligten Raumfenster geöffnet sind. Ein Fenster beschränkt den Start des Sammelauftrags, nicht den tatsächlichen Zeitpunkt des Betretens eines Raums oder die Beendigung der Reinigung. Schließt sich ein Fenster während der Vorbereitung, wird der noch nicht gesendete Auftrag sicher zurückgestellt. Der automatische Versand prüft alle 15 Minuten und nach einem bestätigten erfolgreichen Auftrag erneut, sobald der Roboter bereit ist. Die expliziten manuellen Starts verwenden ihre eigenen Freigaberegeln. Die Wartelistenattribute `room_window_enabled`, `room_timing_allowed` und gegebenenfalls `retry_not_before` zeigen die individuelle zeitliche Freigabe.

## Reinigungsergebnisse pro Raum

| Sensor | Bedeutung |
|---|---|
| Letztes Reinigungsergebnis | `success` oder `failed`; unbekannt bis zum ersten bestätigten Ergebnis |
| Letzter historischer Reinigungsfehler | `blocked_by_door`, `blocked_by_obstacle`, `blocked`, `skipped`, `manual_not_confirmed` oder `not_completed`; bleibt nach Erfolg als historische Information erhalten |
| Letzter fehlgeschlagener Versuch | Korrelierter Zeitpunkt des zuletzt festgestellten Fehlversuchs |
| Aufeinanderfolgende Fehlversuche | Anzahl fehlgeschlagener Versuche seit der letzten bestätigten erfolgreichen Reinigung; Attribut `threshold_reached` für Automationen |
| Frühester Wiederholungsversuch | Zeitstempel ab dem ein erneuter Start grundsätzlich möglich ist; bei keinem aktiven Fehlerintervall unbekannt |

Die Ergebnisattribute enthalten den technischen Fehlercode, die Originalmeldung (soweit verfügbar), eine lesbare Beschreibung, den Zeitpunkt und die Quelle (`dreame`, `manual` oder `recovery`). Ein fehlgeschlagener Start vor dem eigentlichen Reinigungsbefehl zählt nicht als physischer Fehlversuch. Eine manuelle Nichtbestätigung zählt als fehlgeschlagener bzw. nicht bestätigter Versuch. Ein erfolgreicher Abschluss setzt die Fehlversuchsserie zurück, löscht aber nicht die letzte historische Fehlermeldung. Historische Reinigungen werden nicht rückwirkend importiert.

Nach sicherer Korrelation können einzelne positive und negative Raumergebnisse verbucht werden, auch wenn andere Ergebnisse unklar bleiben. Nicht bestätigte Räume bleiben reserviert, bis sie manuell aufgelöst oder bei sicherer Stationsruhe ohne Erfolgsbestätigung erneut eingereiht werden. Explizit blockierte oder übersprungene Räume werden erneut eingeplant, behalten ihre bisherige Wartezeit und bekommen eine Wiederholungswartezeit. Der ursprüngliche Sammelauftrag bleibt bis zur Klärung oder sicheren Wiederherstellung reserviert, um Doppelstarts und mehrdeutige Korrelation zu verhindern. Bereits verbuchte Ergebnisse werden bei erneuter Auswertung nicht wiederholt. Bei widersprüchlichen späteren Ergebnissen bleibt der Restauftrag zur Prüfung offen; eine vorherige Bestätigung wird nicht stillschweigend geändert.

Für die manuelle Auflösung `resolve_batch` werden nur die noch unbestätigten erfolgreichen Raum-IDs angegeben. Bereits verbuchte Ergebnisse bleiben bestehen; ein bereits als fehlgeschlagen verbuchter Raum kann nicht nachträglich als erfolgreich angegeben werden.

Bei aktivierter Fehlerschwelle wird beim Erreichen der Schwelle eine persistente Home-Assistant-Benachrichtigung erstellt. Pro Fehlversuchsserie wird die Schwelle nur einmal gemeldet; nach einem Erfolg kann erneut eine Benachrichtigung ausgelöst werden. Benachrichtigungsfehler verändern die verbuchten Ergebnisse nicht. Für Push-Benachrichtigungen kann eine eigene HA-Automation den Fehlversuchssensor verwenden.

## Branding

![DODENA KATHARCH](custom_components/dodena_cleaning_manager/brand/icon.png)

Die freigegebenen Roboter-Icons werden als `brand/icon.png` (schwarzer Roboter) und `brand/dark_icon.png` (weißer Roboter) sowie in den jeweiligen `@2x`-Größen ausgeliefert. Die ursprünglichen DODENA-Schriftlogos verwenden schwarzes bzw. weißes DOD und rotes ENA; das weiße runde Badge mit roten Ringen bleibt in beiden Varianten erhalten. Alle acht PNG-Dateien haben einen transparenten Außenbereich. Die Icons sind 256 × 256 bzw. 512 × 512 Pixel groß; die Schriftlogos werden proportional auf 128 bzw. 256 Pixel Höhe skaliert.

Home Assistant ab 2026.3 lädt die lokalen Markenbilder automatisch. Der Geräte-Header verwendet das Logo der primären Integration; dies betrifft die von KATHARCH angelegten Raum- und Verwaltungsgeräte, nicht die separat registrierten Dreame-Geräte. Andere Integrationslogos werden nicht überschrieben. Je nach Oberfläche kann Home Assistant ebenfalls das Schriftlogo verwenden. Kein zusätzlicher YAML-Eintrag und keine Frontend-Patches. Das Panel lädt die mitgelieferten statischen Dateien über Home Assistant. Bei einem alten Logo ggf. Browser neu laden bzw. Cache leeren.

Referenzen: https://contributors.home-assistant.io/core/integrations/brands/ und https://github.com/home-assistant/frontend/blob/dev/src/panels/config/devices/ha-config-device-page.ts

### Update auf 0.1.17

Backup erstellen, automatischen Versand deaktivieren und sicherstellen, dass der Roboter in der Station steht. Normale laufende Reinigungen abschließen lassen. Einen bereits festhängenden ungeklärten Auftrag nicht als erfolgreich auflösen; er kann durch die neue Wiederherstellung erneut eingereiht werden. Aktualisieren und HA neu starten. Die Integration nicht löschen. Nach abgeschlossenem HA-Start, der 90-sekündigen Wiederanlaufphase und mindestens fünf Minuten gültiger Stationsbeobachtungen den Reservierungsstatus und die Warteliste prüfen. Bei weiterhin fehlender Telemetrie die neue Diagnose herunterladen. Bei expliziten Raumprofilen in Dreame die individuelle Raumreinigung aktivieren und CleanGenius deaktiviert lassen, sofern es die Raumsteuerung blockiert. In KATHARCH zunächst einen Raum über „Raum jetzt reinigen“ testen, während das zulässige Zeitfenster geöffnet ist. Danach die Dreame-Historie und die bestätigten Raumzeitstempel prüfen. Bei einem Abbruch den neuen Sensor „Letzter Startfehler“ öffnen, die Attribute auslesen und den Fehler beheben, bevor der automatische Versand wieder eingeschaltet wird.

### Startdiagnose und Abschlussprüfung

- Raumabhängige Dreame-Einstellungen können erst nach einem Wechsel der Reinigungsart verfügbar werden. KATHARCH überprüft echte Registry-Ziele und wartet begrenzt auf ihre Freigabe. Nicht verfügbare oder nicht unterstützte Einstellungen werden nicht durch andere Werte ersetzt. Bei einem Abbruch können bereits übertragene Einstellungen in Dreame gespeichert bleiben.
- Der Sensor **Letzter Startfehler** liefert `none`, wenn kein gespeicherter Startfehler vorliegt, sonst einen Fehlercode. Unter `robots` stehen die letzten gespeicherten Probleme pro Roboter, mit Zeitpunkt, Raum-IDs, Details und, soweit vorhanden, Batch-ID und Segmenten. Ein akzeptierter neuer Start entfernt den vorherigen Fehler für diesen Roboter; das ist kein Nachweis einer erfolgreichen Reinigung.
- Beispiele: `profile_preparation_failed` (fehlende, deaktivierte oder nicht unterstützte Raumentität; individuelle Reinigung aus), `profile_timeout`, `profile_not_confirmed`, `map_mismatch`, `robot_not_ready`, `outside_window`, `dispatch_minute_expired`, `telemetry_changed`, `dispatch_uncertain`, `non_room_task`, `non_room_history`. Nicht ausführbare Anforderungen bleiben in der Warteliste. Bei einem unklaren bereits versandten Auftrag ist eine sichere Wiederherstellung oder manuelle Auflösung erforderlich, statt erneut zu starten.
- Die Integration protokolliert den Segmentdienst und die angeforderten Segment-IDs auf INFO-Ebene. Im Sensor „Laufende Sammelaufträge“ stehen `dispatch_service`, `command_at` und verfügbare Korrelationsdaten bzw. `completion_review`. Bei widersprüchlichem Auftragsstatus wird keine automatische erfolgreiche Raumreinigung verbucht. Die Abschlussprüfung beobachtet zusätzlich Zustandsänderungen des Roboters. Eine vollständige Raumzuordnung und positive Abschlussdaten sind weiterhin Voraussetzung.
- Beschädigte oder unbekannte Raumzeitstempel werden als unbekannt behandelt; bei aktiviertem Intervall kann dadurch eine Reinigung fällig werden. Eine Stornierung bleibt als eigener Zeitstempel nachvollziehbar, verschiebt aber die Fälligkeit nicht. Kritische Auftrags- und Reservierungsdaten werden nicht als unbekannte Raumhistorie verworfen.

Bei einem Fehler im Dreame-Raumentitätsstatus (z. B. permanent nicht verfügbare Optionen nach Aktivierung der individuellen Reinigung) auch die installierte Dreame-Integrationsversion prüfen. Ein direkter Zonen- oder Gesamtflächen-Fallback findet nicht statt. Unter „Sammeloptimierung je Roboter“ kann die automatische Aktivierung der individuellen Raumreinigung ausdrücklich erlaubt werden. Ohne diese Freigabe muss sie manuell eingeschaltet werden.

### Adaptive Profile und Abschlussdiagnose

- Bei einer nachweislich modusbedingt nicht anwendbaren optionalen Route wird diese mit Warnung ausgelassen. In den Roboteroptionen kann „Nicht verfügbare Reinigungsroute als Fehler behandeln“ aktiviert werden; dann bleibt der betroffene Raum wartend. Fehlende, mehrdeutige oder nicht bestätigbare Pflichtparameter werden nicht ignoriert.
- Eindeutig raumbezogene Vorbereitungsfehler können betroffene Räume von einem Sammelstart ausschließen. Diese bleiben zur späteren Ausführung wartend; globale Sicherheitsfehler verhindern den gesamten Start.
- Die Sensoren **Letzter Abschlussfehler** und **Profilhinweise** zeigen persistente Fehlercodes und deutsche Erläuterungen (`message`) pro Roboter.
- Verfügbare Profiloptionen werden anhand der identifizierbaren Raumentitäten auf der aktiven Karte gefiltert. Nach einem Moduswechsel den Dialog erneut öffnen. Bereits konfigurierte Werte bleiben zur Korrektur auswählbar.

### Update von 0.1.5

Backup erstellen, Sammelversand deaktivieren, aktive Aufträge auflösen, Dateien ersetzen und Home Assistant neu starten. Die Integration nicht löschen. Bereits gespeicherte Intervalle werden unverändert übernommen. Die neuen Eingabefelder lesen den aktuellen Wert aus dem persistenten Auftragsspeicher; keine zusätzliche Number-Entität und kein manuelles Anlegen von Helfern. Speichern der Raumkonfiguration lädt die Integration wie bisher neu; aktive Reinigungen sollten deshalb vorher abgeschlossen sein.

### Update von 0.1.4

Backup erstellen, Sammelversand deaktivieren, aktive Aufträge auflösen. Dateien einschließlich `brand/` ersetzen und Home Assistant neu starten; Integration nicht löschen. Bestehende Entitäts-IDs, Reinigungsintervalle, Roboterzuordnungen und Sammelregeln bleiben erhalten. Neue optionale Felder werden rückwärtskompatibel gelesen. **Wichtig:** Bestehende manuelle Zuordnungen ohne Karten-ID werden bei Robotern mit numerischen Kartendaten nicht mehr ausgeführt. Vor dem Einschalten des Versands jeden solchen Raum über „Dreame-Raum erkennen“ (bestehenden Raum auswählen) oder „Raum bearbeiten“ auf die korrekte Karte und das korrekte Segment binden. Keine automatische Ableitung aus der gerade aktiven Karte. Zeitstempel und wartende Aufträge bleiben erhalten. Nach Prüfung des Updates den Versand wieder aktivieren.

## Installation

1. Den Inhalt dieses Repositorys nach GitHub in ein eigenes Repository `dodena_cleaning_manager` hochladen, oder den Ordner `custom_components/dodena_cleaning_manager` direkt unter `/config/custom_components/` kopieren. Für den Marketplace ist ein veröffentlichter GitHub-Link erforderlich; eine Katalogfreigabe liegt nicht vor.
2. Home Assistant neu starten. Einstellungen → Geräte & Dienste → Integration hinzufügen → DODENA KATHARCH.
3. Neue Installationen beginnen ohne Beispielräume. Über Konfigurieren Räume hinzufügen, HA-Bereiche übernehmen oder Dreame-Segmente auswählen. Pro Raum Hauptroboter und Segment-ID zuordnen. Segment 0 ohne Roboter bedeutet nicht zugeordnet.
4. **Bei Robotern mit numerischen Karteninformationen muss die Karten-ID ausdrücklich zugeordnet sein.** Der Versand erfolgt nur auf der aktiven, bestätigten Karte. Ohne Karteninformationen ist eine manuelle Zuordnung für ältere Geräte möglich. Keine automatische Kartenumschaltung; Matter wird noch nicht unterstützt.
5. Reinigungsintervalle (0–720 h, 0 deaktiviert) direkt beim Anlegen oder Bearbeiten von Räumen oder über den Number-Regler am Raumgerät setzen und bei Bedarf Aufträge anfordern. Neue Räume ohne angegebenes Intervall und der Sammelversand sind standardmäßig deaktiviert. Erst nach geprüfter Zuordnung den zentralen Schalter für automatischen Sammelversand einschalten.

## Verhalten

- Alle 15 Minuten zur lokalen Minute 00, 15, 30 oder 45: fällige Räume sammeln und bei Freigabe durch die Sammeloptimierung maximal einen Segmentbefehl pro zugeordnetem, verfügbarem Dreame-Roboter versenden. Nach vollständig bestätigtem Erfolg kann ein weiterer bereits wartender Sammelauftrag einmalig geprüft werden, sobald der Roboter wieder sicher angedockt und bereit ist. Die normalen Automatikregeln gelten auch dabei. Vor jedem Befehl werden Zeitfenster und Roboterstatus erneut geprüft; nicht ausgeführte Aufträge bleiben offen. Bei der Zeitumstellung werden wiederholte lokale Minuten anhand ihres UTC-Offsets getrennt behandelt.
- Manuelle Anforderungen sammeln sich sofort; kein direkter Start. Mehrfache wartende Anforderungen pro Raum werden zusammengefasst. Neue normale Anforderungen während eines normalen aktiven Auftrags bleiben als Folgeanforderungen gespeichert. Bei aktiven Spezialaufträgen (separate Intervalle oder einmaliges Profil) werden neue Raumanforderungen abgelehnt, bis der Auftrag aufgelöst ist; so gehen unterschiedliche Auftragsinhalte nicht verloren.
- Intervallprüfung läuft auch bei ausgeschaltetem Sammelversand weiter. Ohne bisherige Reinigung wird ein Raum mit positivem Intervall beim nächsten Termin fällig. Eine Stornierung entfernt den wartenden Auftrag, verschiebt aber die Fälligkeit nicht. Ein bereits fälliger Raum kann bei der nächsten regulären Prüfung erneut eingereiht werden. Für eine längere Unterbrechung den Raum pausieren.
- Status und Aufträge liegen in `.storage/dodena_cleaning_manager.<entry_id>`; vor einem Befehl wird der aktive Sammelauftrag gespeichert. Bei Neustart während des Sendens oder einem unklaren Fehler bleibt der Auftrag gesperrt, statt blind erneut zu starten. Entfernen der Integration löscht den Speicher. Es wird keine Migration alter Helfer vorgenommen.
- Ein angenommener Befehl, Rückkehr zur Station oder Zustand `idle` gilt nicht als Reinigungsnachweis. Die automatische Auswertung nutzt korrelierte Segmentdaten, Reinigungszähler, Historie und ggf. Dreame-Abschlussereignisse. Bereits eindeutig zugeordnete, gesendete Aufträge können nach einem Neustart weiter überwacht werden. Bei fehlendem Startnachweis, widersprüchlicher Historie oder ungültiger Korrelation ist keine automatische Erfolgsbestätigung möglich. Nach bestätigter Stationsruhe kann der Roboter ohne Erfolgsbuchung freigegeben werden. Bei nicht erreichbarem Roboter bleibt der Auftrag gesperrt; nach Wiederherstellung und sicherem Stillstand kann er aufgelöst werden.
- Explizit konfigurierte Raumprofile werden vor dem Start über Dreame-Raumentitäten angewendet. Keine Raumbelegungslogik und keine automatische Kartenumschaltung. Nur die ausdrücklich erlaubte Aktivierung der individuellen Raumreinigung kann eine globale Einstellung ändern. Andere Automationen können parallel Roboterbefehle senden; diese Integration koordiniert nur eigene Aufträge.
- Raumgeräte enthalten Zeitstempel für Anforderung, Reinigung, Stornierung, Saugen, Wischen und Fehlversuche, Ergebnissensoren und den frühesten Wiederholungsversuch sowie drei Binärsensoren, einen allgemeinen Intervallregler, drei Schaltflächen und einen Pausenschalter. Zentral: Warteschlange mit Raum-IDs, aktive Sammelaufträge mit Batch-ID, Status und vorhandenen Beobachtungsdaten, Versandschalter, Roboterfähigkeiten mit lesenden Diagnosedaten. Fälligkeit wird mindestens beim Viertelstunden-Prüftermin und bei jeder Datenänderung aktualisiert.
- Raum-IDs bleiben bei Umbenennung stabil. Die Roboter-/Segmentzuordnung eines aktiven Raums lässt sich erst nach Auflösung des Auftrags ändern. Vor Änderungen der Zuordnung den Sammelversand ausschalten und aktive Aufträge abschließen. Räume ohne wartende oder laufende Aufträge können gelöscht werden. Mit dem Raumschalter lässt sich ein Raum pausieren, ohne seine Zuordnung oder Warteschlange zu verlieren.

## Flexible Raumverwaltung

Einstellungen → Geräte & Dienste → DODENA KATHARCH → Konfigurieren:

- **Raum hinzufügen / bearbeiten:** beliebige Raumzahl ohne feste Liste. Der intern aus dem Namen erzeugte Schlüssel bleibt bei späterer Umbenennung stabil. Ein Raum kann zunächst ohne Roboter eingerichtet werden.
- **HA-Bereich übernehmen:** übernimmt den Namen eines bestehenden Bereichs und verknüpft das neue Raumgerät mit dessen Bereichs-ID. Die Roboterzuordnung erfolgt separat. Im Bearbeitungsdialog lässt sich der Bereich ändern oder entfernen; eine explizit konfigurierte Zuordnung wird beim Laden auf das eigene Raumgerät angewendet. Alte Räume ohne konfigurierte Bereichs-ID behalten ihre HA-Zuordnung.
- **Dreame-Raum erkennen:** Roboter → Karte → Raum auswählen. Die Entitätsattribute `maps` und `rooms` werden anhand eindeutiger Kartennamen zusammengeführt. Auch nicht aktive Karten sind auswählbar. Einen bestehenden Raum neu zuordnen oder einen neuen Raum anlegen. Bei mehrdeutigen oder fehlerhaften Daten wird nicht geraten. Gleiche Segment-IDs auf unterschiedlichen eindeutig identifizierten Karten sind zulässig; alte ungebundene Zuordnungen mit derselben ID können die Zuordnung blockieren. Im Bearbeitungsdialog folgt bei geänderter oder bisher ungebundener Zuordnung eine Kartenauswahl; Segment 0 kann für die geführte Auswahl verwendet werden. Die Zahl der Räume bleibt flexibel. Der aktuelle Kartenname wird zur Anzeige verwendet; die numerische ID ist die stabile Zuordnung. Kartenumbauten mit unveränderter ID und Segmentnummer können nicht zuverlässig erkannt werden.
- **Ersatzroboter verwalten:** pro Raum ein Hauptroboter und beliebig viele weitere Dreame-Roboter, jeweils mit eigenem Segment. Ersatzroboter werden in der Reihenfolge des Hinzufügens geprüft. Segment 0 entfernt einen Ersatzroboter. Um die Reihenfolge zu ändern, Zuordnung entfernen und in gewünschter Reihenfolge hinzufügen. Wenn der Hauptroboter beim Stundenlauf keinen Auftrag annehmen kann, wird der erste verfügbare und gültig zugeordnete Ersatzroboter ausgewählt. Die tatsächliche Auswahl bleibt für diesen Stundenlauf fest. Es wird nicht zwischen Robotern gewechselt, nachdem ein Befehl versucht wurde. Die Sammelregeln gelten für den ausgewählten Roboter; die Auswahl optimiert nicht global die Anzahl aller Roboterstarts. Ersatzroboter nur für denselben physisch erreichbaren Raum eintragen. Keine Mehrfachreinigung desselben logischen Raums. Positive Segment-ID für einen Ersatzroboter führt bei verfügbaren Kartendaten ebenfalls zur Karten-/Raumauswahl. Segment 0 entfernt weiterhin den Ersatzroboter. Ohne Kartendaten nur für ältere, eindeutig manuell konfigurierte Roboter verwenden.
- **Raum aktiv:** persistenter Schalter am Raumgerät. Aus pausiert neue Anforderungen, automatische Fälligkeit, Sammelversand und Vorausschau. Wartende Aufträge, Zeitstempel und Intervalle bleiben erhalten. Manuelle Anforderungen an pausierte Räume werden abgelehnt; Stornieren ist weiterhin möglich. Während eines aktiven Auftrags kann der Raum nicht pausiert werden.
- **Raum entfernen:** erst nach Stornieren/Abschluss aller Aufträge und expliziter Bestätigung. Entfernt die zugehörigen eigenen Registry-Entitäten und, wenn keine fremden Entitäten daran hängen, das Raumgerät. Die alten Zeitstempel bleiben intern archiviert. Der alte interne Raumschlüssel wird nicht neu verwendet; für einen neu angelegten Raum einen anderen eindeutigen Namen wählen. HA-generierte Entity-IDs können durch HA neu vergeben werden; alte Dashboards und Automationen bei Entfernung prüfen.

Konfigurationsänderungen sind mit dem Sammelversand und Auftragsanforderungen synchronisiert. Die Laufzeitinstanz wird vor dem Anwenden geänderter Optionen bis zum automatischen Reload gesperrt. Falls HA die Optionen nicht übernimmt oder der Reload scheitert, Integration manuell neu laden. Falls ein externer Eingriff einen Raum mit offenen Aufträgen aus der Konfiguration entfernt, wird beim Laden sicherheitshalber abgebrochen, statt den Auftrag zu verwerfen; alte Konfiguration aus Backup wiederherstellen. Reguläre Sammelaufträge werden zur Viertelstunde geprüft; nach einem bestätigten Erfolg ist eine zusätzliche sichere Folgeprüfung möglich. Vorgemerkte manuelle Aufträge werden unabhängig davon verarbeitet.

Quellen: https://github.com/Tasshack/dreame-vacuum/blob/master/custom_components/dreame_vacuum/vacuum.py ; https://contributors.home-assistant.io/core/entities/registry/ ; https://github.com/home-assistant/core/blob/dev/homeassistant/helpers/device_registry.py

## Individuelle Raumreinigungsprofile

Unter **Konfigurieren → Raum bearbeiten / Raum hinzufügen** (auch bei direkter Dreame-Raumerkennung) stehen drei neue Einstellungen neben dem vorhandenen Reinigungsintervall zur Verfügung:

| Einstellung | Auswahl |
|---|---|
| Reinigungsart | Dreame-Einstellung übernehmen, nur saugen, nur wischen, saugen und wischen, erst saugen und dann wischen |
| Reinigungsroute | Dreame-Einstellung übernehmen, Schnell (`quick`), Standard (`standard`), Intensiv (`intensive`), Tief (`deep`), je nach Geräteoptionen |
| Wischfeuchtigkeit | 0 = übernehmen; 1–32 = gewünschter Wert, keine Prozentangabe |

Bestehende Räume übernehmen standardmäßig unverändert ihre Dreame-Einstellungen. Bei expliziten Profilen muss die individuelle Raumreinigung in Dreame (`switch.<robot>_customized_cleaning`) bereits aktiviert sein. Die optionale automatische Aktivierung pro Roboter ist standardmäßig aus; bei ausdrücklicher Freigabe wird der Schalter geprüft und aktiviert, aber nach der Reinigung nicht ausgeschaltet. Die konkrete Option und der Feuchtigkeitsbereich werden anhand der tatsächlichen Dreame-Raumentitäten des ausgewählten Roboters geprüft. Insbesondere „erst saugen, dann wischen“ kann global verfügbar sein, ohne als Raumoption verfügbar zu sein. Nicht unterstützte Optionen werden nicht stillschweigend ersetzt. Bei explizitem „nur saugen“ werden Wischparameter nicht übertragen; bei explizitem „nur wischen“ wird die Saugstärke nicht übertragen.

### Erweiterte Parameter (0.1.8)

| Feld | Werte / Bedeutung |
|---|---|
| Reinigungsdurchgänge | 0 = übernehmen; 1, 2 oder 3 innerhalb eines Auftrags (`1x`–`3x`) |
| Saugstärke | übernehmen, leise, standard, stark, turbo |
| Wassermenge | übernehmen, niedrig, mittel, hoch; alternativ zur numerischen Wischfeuchtigkeit |
| Individuelle Wischroute (Mopping Settings) | übernehmen, aus, standard, intensiv, tief; nur bei öffentlicher Dreame-Raumentität `custom_mopping_route` |

Die Wassermenge wird bei fehlender `water_volume`-Raumentität über die dreistufige `mop_pad_humidity`-Raumentität eingestellt (slightly_dry / moist / wet). Eine mehrdeutige oder nicht verfügbare Entität wird nicht durch einen anderen Schreibweg umgangen. Wassermenge und numerische Feuchtigkeit können nicht gleichzeitig explizit eingestellt werden. Ebenso sind die normale Reinigungsroute und die individuelle Wischroute alternative Parameter. Zum Wechsel des Parameters zuerst den anderen Wert auf Übernehmen (bzw. 0) setzen. Ohne öffentliche `custom_mopping_route`-Raumentität die individuelle Wischroute auf Übernehmen lassen. Reinigungsrouten sind modusabhängig und können beim kombinierten Saugen und Wischen nicht verfügbar sein. Der rohe, zusammengesetzte Shortcut-Wert `mopping_settings` wird nicht geschrieben; er besitzt keine verifizierte öffentliche, universelle Schreibschnittstelle. Die Wischroute steuert den unterstützten Teil dieses Werts über die Herstellerintegration. Die tatsächliche Verfügbarkeit wird vor jedem Versand geprüft. Feuchtigkeit wird vor der Route eingestellt, danach werden alle Einstellungen gemeinsam geprüft.

Nach Freigabe und persistenter Reservierung eines Sammelauftrags werden die gewünschten Raumparameter über `select.select_option` und `number.set_value` eingestellt und anhand der HA-Zustände überprüft. Die Entitätszuordnung verwendet die Dreame-Registry-Unique-ID und das zugehörige Gerät sowie den Config-Eintrag, nicht frei umbenennbare Entity-IDs. Bei numerisch bestätigter aktiver Karte, verfügbaren Optionen, erfolgreicher Vorbereitung und weiterhin gültiger automatischer oder manueller Versandfreigabe folgt genau ein `vacuum_clean_segment`-Befehl für alle ausgewählten Räume. Unterschiedliche Profile führen nicht zu Einzelstarts. Bei Fehlern vor dem Reinigungsbefehl bleiben die Aufträge wartend; Details stehen im HA-Protokoll. Ein bereits ausgelöster Reinigungsbefehl mit unklarem Ergebnis wird nach bestätigter Stationsruhe sicher zurückgestellt oder manuell geprüft.

**Hinweis:** Dreame speichert geänderte Raumparameter dauerhaft, auch wenn ein späterer Vorbereitungsschritt scheitert. „Übernehmen“ bedeutet keine weiteren Änderungen, nicht Wiederherstellung früherer Einstellungen. Raumprofilparameter werden nicht automatisch zurückgesetzt. Temporär geänderte Kartenreihenfolgen werden separat wiederhergestellt. Die HA-Zustandsprüfung ist keine unabhängige physische Bestätigung; externe Änderungen in der Dreame-App können nicht atomar ausgeschlossen werden. Keine automatische Kartenumschaltung, keine Änderungen an globaler Saugstärke, Moppwäsche, CleanGenius oder sonstigen globalen Einstellungen. Ersatzroboter verwenden dieselben logischen Raumprofile, sofern unterstützt; andernfalls bleibt der Sammelauftrag offen. Kein automatischer Wechsel zu einem anderen Roboter im selben Zeitfenster nach fehlgeschlagener Vorbereitung.

Update: Backup erstellen, Sammelversand deaktivieren, aktive Aufträge abschließen, Dateien aktualisieren und HA neu starten. Bestehende Räume und Intervalle bleiben erhalten. Zuerst ein kleines Profil mit aktivierter individueller Raumreinigung testen. Erst dann automatischen Versand wieder aktivieren.

Referenzen: https://dv.tasshack.com/guide/entities/room-entities ; https://github.com/Tasshack/dreame-vacuum/discussions/1115

## Reinigungsintervalle in der Raumkonfiguration (0.1.6)

- **Raum hinzufügen / Raum bearbeiten:** Eingabefeld „Reinigungsintervall (h, 0 = aus)“. Bei bestehenden Räumen wird der aktuelle gespeicherte Wert vorgeschlagen, bei neuen Räumen 0. Zulässig sind ganze Stunden von 0 bis 720.
- **HA-Bereich übernehmen:** Intervall direkt beim Anlegen setzen (Standard 0).
- **Dreame-Raum erkennen:** optionales Intervall bei der Segmentauswahl; leer bedeutet bestehendes Intervall unverändert lassen bzw. bei neuem Raum 0. Beim mehrstufigen Anlegen/Bearbeiten bleibt der zuvor eingegebene Wert im Entwurf erhalten, bis die Zuordnung bestätigt wird.
- Der vorhandene Number-Regler bleibt dieselbe Entität. Die Konfigurationsänderung wird beim erfolgreichen Reload einmalig im persistenten Speicher angewendet. Spätere Änderungen am Number-Regler werden durch einen Neustart nicht überschrieben. Ohne explizite Intervalländerung wird kein neuer Aktualisierungseintrag erzeugt.
- 0 deaktiviert nur die automatische Fälligkeit, nicht bereits wartende Aufträge. Eine Änderung löst keinen sofortigen Roboterstart aus. Die Auftragsprüfung erfolgt alle 15 Minuten; Sammeloptimierung, Kartenprüfung und manuelle Anforderungen bleiben unverändert.

## Dreame-Rückmeldung und Fähigkeiten (0.1.5)

- Der zentrale Sensor **Roboterfähigkeiten** zeigt pro konfiguriertem Roboter die gespeicherten Karten, Segmente und verfügbaren Zustands-/Stationsdaten. Reinigungsmodus-Optionen und Waschflächen/-zeitgrenzen werden angezeigt, sofern die Entitäten die entsprechenden Informationen liefern. Die Attribute `segment_attributes` zeigen, ob aktuell Werte vorliegen, nicht ob die Firmware die Funktion grundsätzlich unterstützt.
- Raumprofile aus vorhandenen Shortcuts werden lesend angezeigt (keine Zonenkoordinaten, keine automatische Anwendung und keine Änderung von Shortcut-Einstellungen). Kein Start von Shortcuts. Der Segmentbefehl nutzt die aktuellen Dreame-Einstellungen; explizite DODENA-Raumprofile werden seit 0.1.7 zuvor angewendet.
- Vor Versand auf einer bestätigten numerischen Karte werden Reinigungszähler und letzter Historienzeitpunkt gespeichert, falls verfügbar und die Segmentattribute am Dock leer sind. Bei einem Konflikt vor dem Senden wird der Auftrag zurückgestellt.
- Zweimal pro Minute (:15 und :45) werden ausschließlich lokale HA-Zustände gelesen. Für eine automatische Bestätigung muss während `cleaning` exakt die angeforderte Segmentmenge beobachtet worden sein. Zudem müssen Zähler (+1), neue zeitlich passende Historie vom Typ `Room cleaning`, Karten-ID und abschließender Auftragsstatus zusammenpassen. Bei einzelnen Räumen ist eine exakt beobachtete Segmentzuordnung zusammen mit passender positiver Historie, Zähler und Abschlussstatus ausreichend. Bei mehreren Räumen sind positive Segmentdaten oder ein eindeutig passendes Dreame-Abschlussereignis mit zusätzlicher Historienkorrelation nötig. `skipped_segments` und `blocked_rooms` haben Vorrang. Ein global als beendet gemeldeter Auftrag beweist nicht, dass alle Räume sauber sind.
- Eindeutige Einzelergebnisse werden auch bei nur teilweise geklärten Sammelaufträgen verbucht. Nicht gereinigte Räume werden mit ursprünglicher Wartezeit neu eingeplant und bleiben bis zum Ende der ursprünglichen Reservierung gesperrt. Nicht ausreichend belegte Ergebnisse werden erst nach sicherer Stationsruhe zurückgestellt oder manuell aufgelöst. `last_success` nutzt bei verlässlicher Korrelation den beobachteten Abschlusszeitpunkt, sonst den Bestätigungszeitpunkt; dies ist nicht der exakte physische Endzeitpunkt jedes Raums.
- Nach einem Neustart oder einer unterbrochenen/mehrdeutigen Beobachtung wird nicht blind bestätigt oder erneut gesendet. Ein Neustart kann bei gültigem, gespeichertem Versandnachweis die Beobachtung fortsetzen; eine noch fehlende Segmentzuordnung braucht einen neuen exakten Start- oder Abschlussnachweis. Ungültige oder nicht verifizierbare Aufträge bleiben bis zur sicheren Wiederherstellung oder manuellen Prüfung gesperrt; ungültige Evidenz wird nicht wieder als gültig markiert. Parallel ausgelöste Herstellerbefehle lassen sich nicht mit einer garantierten externen Auftrags-ID unterscheiden; für den Test keine anderen Reinigungen starten.
- Die automatische Auswertung ist bewusst konservativ. Segmentattribute können im Ruhezustand leer sein; ihre Verfügbarkeit im Betrieb hängt vom Gerät ab. Sind diese Werte auch im Betrieb nicht verfügbar, sind keine automatischen Erfolgsbestätigungen möglich; die sichere Wiederherstellung hängt von den verfügbaren Stations- und Aufgabeninformationen ab. Tatsächliche Shortcut-Profilanwendung, automatische Kartenwechsel, Raumfläche-Import und Matter sind nicht implementiert.

Dokumentation: https://dv.tasshack.com/guide/services/vacuum-services und https://dv.tasshack.com/guide/entities/room-entities.

## Sammeloptimierung (seit 0.1.2)

Einstellungen → Geräte & Dienste → DODENA KATHARCH → Konfigurieren → **Sammeloptimierung je Roboter**. Mindestens ein Raum muss einem Roboter zugeordnet sein. Die Einstellungen gelten unabhängig pro Roboter; die Raumfläche und abweichende Wartezeit werden in der jeweiligen Raumkonfiguration gepflegt.

| Einstellung | Standard | Wertebereich / Bedeutung |
|---|---:|---|
| Sammeloptimierung aktiv | Ja | Aus = Versand offener Räume zur Viertelstunde ohne Mindestfreigabe, unter Beachtung der Obergrenze |
| Mindestanzahl Räume | 3 | 1–255 |
| Maximale Wartezeit | 4 h | 1–720 h |
| Mindestfläche | 0 m² | 0–10.000 m²; 0 deaktiviert |
| Maximale Räume pro Auftrag | 0 | 0 unbegrenzt, sonst mindestens Mindestanzahl |
| Dringende Aufträge erlauben | Ja | Freigabe bei Dringlichkeit zum nächsten regulären Termin |
| Vorausschau | 0 h | 0–720 h; 0 deaktiviert; nur allgemeine Intervalle |
| Startzeitfenster | Aus | Optional täglich; Beginn inklusiv, Ende exklusiv, lokale HA-Zeit |
| Raumfläche | 0 m² | 0–10.000 m²; unbekannte Fläche zählt nicht mit |
| Abweichende Wartezeit pro Raum | 0 h | 0 = Roboterstandard, sonst 1–720 h |

Die Freigabekriterien sind **ODER**-verknüpft: Mindestanzahl, konfigurierte Mindestfläche der wartenden Räume, abgelaufene Wartefrist oder zugelassener dringender Auftrag. Die Wartefrist ist ein Freigabekriterium, keine garantierte Startzeit: Automatisch wird alle 15 Minuten geprüft; bis zur nächsten Prüfung können nach Fristablauf 15 Minuten vergehen; belegte Roboter, Obergrenzen, ausstehende Bestätigung oder Fehler können weiter verzögern. Überfällige Räume haben Vorrang, danach dringende und anschließend die frühesten Fristen. Die Obergrenze gilt für die gesamte tatsächlich ausgewählte Segmentliste. Ein nicht versendeter Raum bleibt in der Warteschlange. Die Mindestfläche bezieht sich auf die wartenden Räume vor Anwendung der Obergrenze, nicht auf eine garantierte gereinigte Fläche.

Bei aktiviertem automatischem Dreame-Moppwechsel gelten die Freigabekriterien je Moppart. Ein Auftrag wird auch unter der Mindestanzahl freigegeben, sobald bis zur ersten Wartefrist in dieser Gruppe kein weiterer Raum mit derselben Moppart an einem erlaubten Sammeltermin hinzukommen kann. Fälligkeit, Startzeitfenster und Wiederholungswartezeiten fließen in diese Prüfung ein. Ein offener Raum mit Mopp A und zwei offene Räume mit Mopp B ergeben einen Einzelraumauftrag für A und einen Sammelauftrag für B. Die Aufträge laufen nacheinander. Reine Saugaufträge werden separat gesammelt. Ist eine Moppzuordnung auf der aktiven Karte nicht lesbar, bleibt der betroffene Raum wartend.

Vorausschau berücksichtigt nur das allgemeine Intervall, keine getrennten Saug-/Wischintervalle. Sie ergänzt **nur einen bereits freigegebenen Auftrag** um zugeordnete, demnächst fällige Räume mit bestätigter früherer Reinigung und ohne spätere Stornierung. Bei getrennten Moppaufträgen muss die Moppart übereinstimmen. Sie erzeugt keinen eigenständigen Start. Bei abgebrochenem Versand vor dem eigentlichen Befehl werden vorgezogene Räume zurückgesetzt. Nach einem tatsächlich versuchten Befehl gelten sie als reguläre Aufträge und können bei fehlgeschlagener Reinigung erneut eingeplant werden. Das kann bei großem Vorlauf zu häufigeren Raumreinigungen führen.

Beispiel: Küche 08:05, Bad 08:50, Esszimmer 09:40 → eine Prüfung spätestens zur nächsten Viertelstunde nach Freigabe, sofern der Roboter bereit ist. Aufträge für andere Roboter zählen nicht dazu. Wiederholte Anforderungen erhöhen die Raumanzahl nicht. Eine dringende Wiederholungsanforderung stuft den vorhandenen Auftrag hoch und erhält dessen ID und Wartebeginn.

Ziel sind weniger separate Starts und damit weniger potenzielle Moppwaschzyklen. Zwischenwäschen werden weiterhin vom Dreame-Gerät bestimmt. Es werden weder Wasserverbrauch gemessen noch Moppwascheinstellungen verändert. Seit 0.1.7 können explizite Raumreinigungsprofile vor einem Sammelauftrag über die Dreame-Raumentitäten angewendet werden. Separate Saug- und Wischintervalle werden seit 0.1.9 bei der Fälligkeit berücksichtigt.

### Update von 0.1.1

Vor dem Update Home Assistant sichern, den automatischen Versand deaktivieren und aktive Aufträge auflösen. Dateien ersetzen, HA neu starten, Integration nicht löschen. Vorhandene Raum-IDs, Entitäts-IDs, Intervalle, wartende und aktive Aufträge bleiben im bisherigen Speicherformat erhalten. Alte wartende Aufträge werden als nicht dringend behandelt, ihr ursprünglicher Zeitstempel dient als Wartebeginn. Neue Einstellungen verwenden die oben genannten Standardwerte, auch bei vorhandenen Robotern; der zentrale Versandschalter behält seinen gespeicherten Zustand. Für unverändertes bisheriges Verhalten Sammeloptimierung pro Roboter ausschalten. Nach Überprüfung wieder aktivieren.

## Jetzt reinigen (0.1.8)

Am zentralen Verwaltungsgerät gibt es einen Button für die gesamte Warteliste sowie einen Button pro zugeordnetem Roboter. Die Aktion `clean_now` ist ebenfalls verfügbar. Sie startet ausschließlich bereits wartende, freigegebene und gültig zugeordnete Räume; sie sammelt keine neu fälligen Räume und zieht keine vorausschauenden Räume vor. Der automatische Versandschalter, reguläre Zeitfenster und reguläre Wiederholungswartezeiten werden bei dieser ausdrücklichen manuellen Anforderung umgangen. Eine konfigurierte maximale Raumzahl gilt weiterhin. Die vorgemerkten Auftrags-IDs werden nach Moppart gruppiert und nacheinander abgearbeitet, ohne laufende Reinigungen zu unterbrechen. Neu fällige Aufträge werden nicht in die manuelle Vormerkung aufgenommen. Ein bereits versuchter Auftrag wird bei einem Fehlschlag nicht automatisch erneut manuell gestartet; er bleibt in der normalen Warteliste. Bei belegtem Roboter, falscher Karte, fehlender Bereitschaft oder ungeklärtem aktivem Batch erfolgt kein Start. Nicht ausführbare Vormerkungen bleiben bis zur Abarbeitung, Stornierung oder Deaktivierung des Raums erhalten. Bei einer bekannten Dreame-Signaturinkompatibilität gilt eine automatische Sperrfrist von sechs Stunden; ein erneuter ausdrücklicher Druck auf „Jetzt reinigen“ erlaubt eine weitere Prüfung. Die HA-Entitätsberechtigungen gelten für die Buttons; der integrationsweite Dienst wird als Admin-Service registriert.

Alle Roboter:

```yaml
action: dodena_cleaning_manager.clean_now
```

Nur ein Roboter:

```yaml
action: dodena_cleaning_manager.clean_now
data:
  robot: vacuum.herbert
```

## Gezielte Sofortreinigung und Zeitpläne (0.1.9)

### Drei unterschiedliche Sofortaktionen

- **Raum jetzt reinigen** am Raumgerät: fordert den ausgewählten Raum an und versucht ausschließlich diesen Raum zu starten. Die übrige Warteliste wird nicht mitversendet. Ein bereits laufender Raum wird nicht erneut eingeplant.
- **Jetzt reinigen** am Verwaltungsgerät oder roboterbezogen: versucht den Versand der bereits wartenden Räume.
- **Alle Räume jetzt reinigen** am Verwaltungsgerät: fordert alle aktiven, zugeordneten Räume an, unabhängig von deren Intervall. Pausierte, unzugeordnete und bereits aktive Räume werden nicht neu angefordert. Vorhandene einmalige Profile werden dabei nicht überschrieben.

Die Einzelraum-Sofortaktion speichert einen priorisierten Auftrag persistent, umgeht bei ausdrücklicher manueller Anforderung Pausierung, Zeitfenster und Wiederholungswartezeit und wartet auf den Abschluss der laufenden Reinigung. Ein neuer Auftrag beginnt erst bei sicherer Roboterbereitschaft und freiem Raumzugang. Die zentralen Aktionen beachten weiterhin die regulären Freigabebedingungen.

```yaml
action: dodena_cleaning_manager.clean_room_now
data:
  room: kuche
```

```yaml
action: dodena_cleaning_manager.clean_all_now
```

### Einmalige Reinigungsparameter

Die Aktionen `request_cleaning` (sammeln) und `clean_room_now` (gezielt starten) akzeptieren optionale einzelne Profilfelder im Aktionseditor oder alternativ ein Objekt `profile` in YAML. Beispiel, wenn Saugstärke und Durchgänge im normalen Raumprofil ausdrücklich eingestellt sind:

```yaml
action: dodena_cleaning_manager.request_cleaning
data:
  room: kuche
  profile:
    suction_level: turbo
    cleaning_times: 2
```

Zulässige Schlüssel: `cleaning_mode`, `cleaning_route`, `wetness_level`, `cleaning_times`, `suction_level`, `water_volume`, `custom_mopping_route`. Die Werte entsprechen den normalen Raumprofilen. Für tatsächlich veränderte Felder müssen sowohl Ausgangs- als auch Zielwert explizit konfiguriert sein (kein Wechsel von oder zu `inherit` bzw. 0). Dies verhindert ein ungewolltes späteres Übernehmen des geänderten Werts. Unbekannte oder widersprüchliche Felder werden abgewiesen. Die Änderung wird auftragsbezogen gespeichert und bei Fehlschlag für diesen Auftrag erneut verwendet. Ein bestehender normaler wartender Auftrag kann durch die explizite Profilaktion angepasst werden; inkompatible Spezialaufträge müssen zuvor storniert oder abgeschlossen werden. Das reguläre DODENA-Raumprofil wird nicht verändert und beim nächsten entsprechenden regulären Auftrag erneut angewendet. Dreame selbst speichert Einstellungen dauerhaft; kein unmittelbarer Geräte-Rollback nach Ende oder Stornierung. Bei zwischenzeitlichen externen Reinigungen können die geänderten Dreame-Werte noch wirksam sein.

### Getrennte Saug- und Wischintervalle

Im Raumdialog zusätzlich **Saugintervall** und **Wischintervall** (je 0–720 ganze Stunden) einstellen. Sind beide 0, gilt das allgemeine Reinigungsintervall. Sobald eines positiv ist, gilt ausschließlich die separate Terminplanung; das andere Intervall kann 0 sein. Eine explizite normale Reinigungsart ist Voraussetzung. Manuelle Raumanforderungen verwenden das normale Profil, außer bei ausdrücklich gewähltem einmaligem Profil.

Beispiel: Küche saugen alle 24 h, wischen alle 48 h. Sind beide fällig, wird ein kombinierter Auftrag geplant (bei normaler Reinigungsart `mopping_after_sweeping` entsprechend nacheinander); sonst nur der fällige Modus. Unterschiedlich fällige Räume können weiterhin in einem Sammelauftrag kombiniert werden. Nur unterstützte Dreame-Raummodi werden ausgeführt. Der Sensor „Letztes bestätigtes Saugen“ bzw. „Letztes bestätigtes Wischen“ speichert den korrelierten Abschlusszeitpunkt der jeweiligen erfolgreichen Reinigungsart, soweit bestimmbar, sonst den Bestätigungszeitpunkt. Eine reine Saugfahrt setzt das Wischintervall nicht zurück. Alte bzw. geerbte Reinigungsmodi ohne gesicherten expliziten Modus werden nicht nachträglich als Saugen oder Wischen gewertet. Ohne bisherigen Einzelzeitstempel wird der jeweilige Modus beim nächsten regulären Prüftermin fällig. Stornieren entfernt nur den Auftrag; die getrennten Fälligkeiten bleiben bestehen. Vorausschau wird für getrennte Intervalle nicht angewendet. Die separaten Intervalle werden im Raumdialog gespeichert; die bisherige Number-Entität steuert nur das allgemeine Intervall.

### Erlaubtes Startzeitfenster

Unter Sammeloptimierung je Roboter das Zeitfenster aktivieren und Beginn/Ende im Format `HH:MM` eingeben, z. B. `08:00` bis `20:00`. Über Mitternacht laufende Fenster sind möglich. Automatische und zentrale manuelle Sammelstarts außerhalb des Fensters sind gesperrt; explizite Einzelraum-Sofortaufträge sind ausgenommen; wartende Anforderungen werden gespeichert. Die Endzeit ist exklusiv und ein laufender Auftrag wird nicht abgebrochen. Die Regel bezieht sich auf die Home-Assistant-Zeitzone, einschließlich Zeitumstellung. Ein Start am Rand des Fensters wird vor dem Senden erneut geprüft.

### Gerätespezifische Feuchtigkeitssteuerung

Bei vorhandener eindeutiger Raumzuordnung auf der aktiven Karte wird anhand der registrierten Dreame-Raumentitäten zwischen numerischer Feuchtigkeit und grober Wassermenge unterschieden. Bei bekannter numerischer Steuerung wird die nicht konfigurierte grobe Alternative ausgeblendet (und umgekehrt). Bereits gesetzte Werte bleiben zur Korrektur sichtbar. Bei unbekannter Zuordnung, inaktiver Karte oder Ersatzrobotern können beide Eingaben erscheinen; nach Auswahl der aktiven Karte den Raum erneut bearbeiten. Keine automatische Umrechnung zwischen 1–3 und 1–32. Stationswasser und Moppwäsche werden nicht gesteuert.

## Automationsaktionen

Die integrationsweiten Aktionen erfordern bei direkten Benutzeraufrufen Administratorrechte; HA-interne Automationen ohne Benutzerkontext bleiben möglich. Raum-Schaltflächen verwenden die normalen HA-Entitätsberechtigungen. `successful_rooms` muss eine Liste sein.

```yaml
action: dodena_cleaning_manager.request_cleaning
data:
  room: kuche
  urgent: true  # optional, default false; kein sofortiger Start
```

```yaml
action: dodena_cleaning_manager.cancel_request
data:
  room: kuche
```

Nur tatsächlich erfolgreich gereinigte Räume bestätigen. Die Batch-ID aus dem Attribut `batches` des zentralen Sensors kopieren; der Roboter muss sich im Zustand `idle` oder `docked` befinden und die Reinigung tatsächlich beendet sein. Nicht bestätigte Räume werden neu eingeplant, bestehende Folgeaufträge bleiben erhalten. Die leere Liste `[]` bedeutet kein Raum erfolgreich. Ein alter Batch kann nicht versehentlich einen neueren bestätigen.

```yaml
action: dodena_cleaning_manager.resolve_batch
data:
  robot: vacuum.beispiel
  batch_id: "HIER_TATSAECHLICHE_BATCH_ID_EINTRAGEN"
  successful_rooms:
    - kuche
    - bad
```

## Architektur

Modular: `model.py` (Auftragsmodell), `manager.py` (Speicherung/Koordination), `optimizer.py` (reine Sammelregeln), `windows.py` (lokale Startfenster), `profiles.py` (auftragsbezogene Profile), `room_config.py` (Raumzuordnung und Segmenterkennung), `registry.py` (gezielte Registry-Bereinigung), `adapters/dreame.py` (Herstellerschnittstelle), `capabilities.py` (lesende Karte/Profil-Erkennung), `completion.py` (reine Ergebniskorrelation), `config_flow.py` (GUI), Entity-Plattformen.


Dreame-Service: https://dv.tasshack.com/guide/services/vacuum-services
Marketplace-Struktur: https://contributors.home-assistant.io/marketplace/guides/integrations/

### Zusätzliche Verlaufs- und Wasserlernquellen ab 0.1.24

Explizite Segment-Abschluss- und Stationszählerfelder im korrelierten Dreame-Verlauf werden ausgewertet, falls die installierte Dreame-Version sie im Verlaufssensor bereitstellt. Eine ausgewählte Raumliste allein ist kein Abschlussnachweis. Die stabile gespeicherte Karten-ID hat Vorrang vor der temporären Karten-ID. Ein optionaler Adapter liest zusätzlich den lokal vorhandenen Dreame-Historienspeicher (Objektstruktur von v2.0.5). Es werden keine eigenen Cloud-Anfragen, Karten-Downloads oder Schreibzugriffe auf Dreame durchgeführt.

Für Frisch- und Schmutzwasser gibt es zusätzlich einen getrennt kalibrierten Flächen-/Waschzyklus-Ansatz. Er ermöglicht Schätzungen aus der bestätigten Gesamtwischfläche und der Anzahl der Moppwäschen auch bei unbekannter Verteilung unterschiedlicher Raumfeuchtigkeit. Die bisherigen feuchtigkeitsgewichteten Kalibrierungen bleiben getrennt erhalten. Beide Ansätze benötigen vollständige bestätigte Tankzyklen; die Werte sind keine direkten Durchflussmessungen.


### Historische Abschlussnachweise und Kartenflächen ab 0.1.25

`adapters/dreame_history.py` liest die bereits von Dreame geladenen `CleaningHistory`-/`MapData`-Objekte aus dem zuständigen Konfigurationseintrag. Eine fehlende oder nicht unterstützte Objektstruktur lässt die Auswertung auf die bisherigen HA-Entitäten zurückfallen. Der Adapter fordert keine Karten an und speichert keine Kartenbilder, Cloud-Schlüssel oder Koordinaten.

Ein vollständiger historischer Raumabschluss setzt den exakt korrelierten Raumauftrag, eine neue Historie, genau einen Zählerschritt, die gespeicherte Karte, die passenden ausgewählten und im Fortschritt durchlaufenen Räume sowie einen normalen, fehlerfreien Gesamtabschluss ohne übersprungene oder blockierte Räume voraus. Angeforderte Reinigungsmodi und explizite Durchgangszahlen dürfen nicht widersprechen. Die per Schritt standardmäßig falschen `completed`-Flags werden nicht als Abbruch interpretiert. Ein Start ohne passende Live-Beobachtung kann innerhalb eines begrenzten Zeitfensters auch nach einem Neustart durch die Historie bestätigt werden; nach sicherer Freigabe eines ungeklärten Auftrags erfolgt keine automatische rückwirkende Buchung. Zwischenladen wird als laufende Auftragsphase behandelt.

Die Planung kennzeichnet vier Flächenqualitäten: **Kartenfläche** (geometrische Bodenpixel der gespeicherten Karte), **kalibrierte Schätzung** (vergleichbare Sammelflächen oder mit der Gesamtfläche abgeglichene historische Geometrie), **gemessen** (direkte Raumbeobachtung) und **gelernt** (mehrere konsistente direkte Raumbeobachtungen). Schätzungen werden mit `≈` gekennzeichnet und ersetzen keine direkten Messungen. Historische geometrische Anteile werden nur bei bestätigten, vergleichbaren Einzeldurchgängen skaliert; mehrfach durchlaufene oder gemischte Aufgaben werden nicht willkürlich aufgeteilt. Die Fortschrittsschritte liefern den Gesamtendzeitpunkt und Reinigungsprofile, aber keine verlässliche aktive Reinigungsdauer pro Raum.

Explizite Moppwasch- und Staubentleerungszahlen aus demselben historischen Auftrag werden einmalig übernommen. Historisch bestätigte Reinigungsmodi, Durchgänge und Feuchtigkeit können die Ressourcenklassifizierung ergänzen. Ein unterbrochener Tank-Lernzyklus bleibt auch mit bekannten Waschzahlen ungültig. Verbrauchsmengen werden erst nach einem vollständigen bestätigten Tankzyklus geschätzt.


### Viertelstundenplanung und Auftragsdiagnose ab 0.1.26

Die regulären Prüfminuten sind 00, 15, 30 und 45. Startprognose, Raumfälligkeit und Sammelplanung verwenden denselben Takt. Nach bestätigtem Gesamterfolg erfolgt für bereits wartende Arbeit eine zusätzliche einmalige Prüfung bei sicherer Stationsbereitschaft. Sie verwendet die regulären Automatik- und Sicherheitsbedingungen. Ein Neustart holt verpasste Prüftermine nicht nach.

Stillstand außerhalb der Station wird als `undocked_completion_stalled` diagnostiziert, wenn der Roboter keine aktive Reinigung und keinen Fehler meldet. Das ist ein Verdacht auf eine Stations- oder Moppwechselstörung, kein mechanischer Sensornachweis. Der Auftrag bleibt reserviert; erst die bestätigte sichere Stationsruhe erlaubt die Wiederfreigabe. Unverifizierte Räume erhalten keinen Erfolgszeitstempel.

Die Diagnose zeigt `completion_progress`, `historical_cache` und `geometry` mit kompakten Verfügbarkeits- und Ablehnungsgründen. Kartenflächen können auf die dekodierte Rohkarte zurückfallen, wenn die optimierte Karte weniger nutzbare Raumsegmente enthält. Die Kartenfläche bleibt ein Schätzwert. Das Dashboard unterscheidet Sammelaufträge, aktuell gemeldete Reinigungsräume, gemeldete Raumabschlüsse und Prüfbedarf. Für den aktuellen Reinigungsraum müssen eine frische Dreame-Fortschrittsstufe, Karten-ID, Aufenthaltsraum und aktive Reinigung übereinstimmen. Fehlen diese Daten, wird nur die Sammelauftragszugehörigkeit angezeigt.


### Wartungshinweise und Startdiagnose ab 0.1.27

Der zentrale Gesundheitsklassifizierer unterscheidet normale Telemetrie, ausdrücklich geprüfte Wartungshinweise, Betriebsstörungen und unbekannte Zustände. `clean_mop_pad` (Dreame v2.0.5: 114) kann einen belegten Reinigungsabschluss, die sichere Wiederherstellung und einen ansonsten zulässigen Start nicht allein verhindern. Weitere Fehler, widersprüchliche Fehlercodes, fehlende verlässliche Fehlerdaten und aktive Stationsprobleme werden konservativ behandelt. Erkannte Versorgungssperren der Station verhindern neue Aufträge; ein bereits belegter Reinigungsabschluss wird separat bewertet. Meldungen werden nicht automatisch am Gerät quittiert.

Die DODENA-Geräteentitäten **Betriebsstörung** und **Wartungshinweis** können für separate Dashboard-Anzeigen verwendet werden. Die Reinigungsplanung zeigt den nächsten regulären Prüftermin, die letzte Prüfung, die zeitlich früheste Freigabe und konkrete aktuelle Blockierungsgründe. Ein abgelehnter Startbefehl wird separat von einem fehlgeschlagenen Reinigungsauftrag angezeigt. Ungeklärte aktive Aufträge werden weiter anhand der verfügbaren Abschlussdaten geprüft. Die Diagnose enthält einen UTC-Erstellungszeitpunkt sowie kompakte Gesundheits- und Warteschlangendaten.


### Raumbezogene Türfreigabe ab 0.2.0

In der Seitenleiste **DODENA KATHARCH → Räume → Türfreigabe & NFC** beim gewünschten Raum öffnen (Administrator). Dort die binären Türkontakte zuordnen, die für seinen Zugang offen sein müssen. Es können mehrere Kontakte ausgewählt werden; derselbe Kontakt kann mehreren Räumen zugeordnet werden (z. B. eine gemeinsame Durchgangstür). Alle ausgewählten Kontakte müssen in Home Assistant den internen Zustand `on` (offen) melden. `off` (geschlossen), fehlende, nicht verfügbare, unbekannte oder nur wiederhergestellte Zustände blockieren den Start. Nur tatsächlich als Türkontakt geeignete binäre Sensoren auswählen. Eine leere Auswahl hebt die Türprüfung für diesen Raum auf.

Die Türfreigabe gilt vor der Sammeloptimierung, für vorgezogene Räume, Ersatzroboter, automatische Folgeaufträge, manuelle Warteschlangen und Einzelraum-Sofortaufträge. Die Prüfung wird während der Vorbereitung und unmittelbar vor der Übergabe des Reinigungsauftrags wiederholt. Ein geschlossener Raum bleibt mit seiner ursprünglichen Fälligkeit bzw. Anfrage in der Warteschlange und verursacht keinen Reinigungsfehlversuch. Zugängliche Räume nehmen weiterhin an der Sammelplanung teil. Ein türgesperrter Sofortauftrag reserviert keinen Roboter und kann keine andere Reinigung unterbrechen. Wird die Freigabe während einer noch nicht übergebenen Vorbereitung entzogen, wird die Reservierung ohne Reinigungsstart zurückgenommen; bereits begonnene sichere Wiederherstellungsvorgänge bleiben von der Türsperre getrennt.

Die automatische Planung prüft wartende Räume zur nächsten zulässigen Viertelstunde bzw. bei einer zulässigen Folgeprüfung nach bestätigtem Auftrag. Türereignisse aktualisieren die Anzeige, lösen aber selbst keinen neuen automatischen Reinigungsauftrag aus. Vorgemerkte manuelle und Sofortaufträge werden bei der regulären Laufzeitüberwachung erneut freigegeben, sobald alle Kontakte offen sind und die entsprechenden Sicherheitsbedingungen erfüllt sind. Eine bereits übergebene Reinigung wird beim Schließen einer Tür nicht automatisch abgebrochen. Die Türfreigabe berücksichtigt den in Home Assistant bekannten Sensorzustand zum Zeitpunkt der Auftragsübergabe; sie ist kein mechanischer Nachweis eines freien Fahrwegs.

Die Reinigungsplanung und der Warteschlangensensor zeigen die Türfreigabe bzw. den Sperrgrund an. Die Diagnosedaten enthalten aggregierte Türfreigabestatus und den Sperrgrund eines wartenden Segments, jedoch keine Türsensor-Entitäts-IDs.

### NFC/RFID pro Raum

Im selben Raumeditor optional zwei unterschiedliche Home-Assistant-Tag-IDs eintragen: **Reinigung anfordern** (normale Warteliste) und **Priorisierte Reinigung** (Start erst nach Abschluss laufender Reinigung und sicherer Freigabe). Dazu muss der Leser ein Home-Assistant-Ereignis `tag_scanned` mit der entsprechenden ID auslösen. IDs erhält man aus der HA-Tag-Verwaltung. Mehrfachscans eines wartenden oder laufenden Raums erzeugen keine Doppelaufträge. Die Prioritätsmarke kann einen normalen wartenden Auftrag hochstufen. Pausierte Räume werden durch Tags nicht aktiviert. Eine ID darf nicht mehreren Raum- oder Wartungsaktionen zugeordnet sein. Die Einstellungen werden ohne Integrationsneustart gespeichert.

### Karte

**Karte** zeigt die in der Dreame-Integration bereitgestellte Live-Kamera und verfügbare gespeicherte Etagenkarten zugeordneter Roboter. Das Kamerabild enthält die von Dreame gelieferten Positionen und Fahrwege. KATHARCH ergänzt Raumstatusmarker nur bei eindeutiger Karten-/Segmentzuordnung und gültiger Kamerakalibrierung. Gespeicherte Karten sind keine Live-Positionsanzeige. Ohne passend verfügbare Kameradaten wird keine Karte bzw. kein Marker erfunden.
