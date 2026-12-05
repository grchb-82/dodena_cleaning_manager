# DODENA Cleaning Manager

Version **0.1.3 – Branding und Sensor-Korrektur (experimentell)**. Eigenständige Auftragsverwaltung für Home Assistant. Keine Cloud-Zugangsdaten und keine YAML-Helfer nötig.

## Branding (neu in 0.1.3)

![DODENA Cleaning Manager](custom_components/dodena_cleaning_manager/brand/icon.png)

Das freigegebene Saugroboter-Icon mit rundem DODENA-Symbol wird als `brand/icon.png` und `brand/icon@2x.png` lokal ausgeliefert. Das originale DODENA-Schriftlogo (ohne Roboter) liegt als `brand/logo.png` und `brand/logo@2x.png` vor. Die Schriftlogo-Dateien sind proportional skaliert und auf den sichtbaren Inhalt zugeschnitten; für dunkle Oberflächen gibt es Varianten mit weißem Hintergrund, damit das schwarze DOD sichtbar bleibt. Das Saugroboter-Icon wurde lediglich proportional verkleinert, nicht neu gestaltet.

Home Assistant ab 2026.3 lädt die lokalen Markenbilder automatisch. Der Geräte-Header verwendet das Logo der primären Integration; dies betrifft die vom Cleaning Manager angelegten Raum- und Verwaltungsgeräte, nicht die separat registrierten Dreame-Geräte. Andere Integrationslogos werden nicht überschrieben. Je nach Oberfläche kann Home Assistant ebenfalls das Schriftlogo verwenden. Kein zusätzlicher YAML-Eintrag, keine Frontend-Patches, keine eigenen HTTP-Endpunkte. Bei einem alten Logo ggf. Browser neu laden bzw. Cache leeren.

Referenzen: https://contributors.home-assistant.io/core/integrations/brands/ und https://github.com/home-assistant/frontend/blob/dev/src/panels/config/devices/ha-config-device-page.ts

### Update von 0.1.2

Backup erstellen, Sammelversand deaktivieren, aktive Aufträge auflösen. Dateien einschließlich `brand/` ersetzen und Home Assistant neu starten; Integration nicht löschen. Speicherformat, Entitäts-IDs, Reinigungsintervalle, Roboterzuordnungen und Sammelregeln bleiben unverändert. Nach Prüfung des Updates den Versand wieder aktivieren.

## Installation

1. Den Inhalt dieses Repositorys nach GitHub in ein eigenes Repository `dodena_cleaning_manager` hochladen, oder den Ordner `custom_components/dodena_cleaning_manager` direkt unter `/config/custom_components/` kopieren. Für den Marketplace ist ein veröffentlichter GitHub-Link erforderlich; eine Katalogfreigabe liegt nicht vor.
2. Home Assistant neu starten. Einstellungen → Geräte & Dienste → Integration hinzufügen → DODENA Cleaning Manager.
3. Optional die neun vorbereiteten Räume anlegen. Über Konfigurieren Räume hinzufügen/bearbeiten. Pro Raum Dreame-`vacuum`-Entität und Segment-ID eintragen. Segment 0 ohne Roboter bedeutet nicht zugeordnet.
4. **Alle Segmente eines Roboters müssen auf derselben aktiven Karte liegen.** Mehrere Karten pro Roboter, Kartenwechsel und automatische Kartenvalidierung sind in 0.1.3 nicht implementiert. Segment-IDs in der Dreame-Integration prüfen. Matter wird noch nicht unterstützt.
5. Unter den Raumgeräten die Reinigungsintervalle (0–720 h, 0 deaktiviert) setzen und bei Bedarf Aufträge anfordern. Anfangs sind Intervalle und Sammelversand deaktiviert. Erst nach geprüfter Zuordnung den zentralen Schalter für automatischen Sammelversand einschalten.

## Verhalten

- Jede lokale halbe Stunde (XX:30): fällige Räume sammeln und bei Freigabe durch die Sammeloptimierung maximal einen Segmentbefehl pro zugeordnetem, verfügbarem Dreame-Roboter versenden. Bei belegtem Roboter bis zur nächsten Stunde warten. Kein automatischer Nachholstart außerhalb der Minute XX:30. Vor jedem Befehl wird das Zeitfenster und der Roboterstatus erneut geprüft; bei Ablauf des Fensters bleiben weitere Aufträge offen. Bei der Zeitumstellung werden die beiden 02:30-Zeitpunkte mit unterschiedlichem UTC-Offset als getrennte Stunden behandelt.
- Manuelle Anforderungen sammeln sich sofort; kein direkter Start. Mehrfache wartende Anforderungen pro Raum werden zusammengefasst. Neue Anforderungen während eines aktiven Auftrags bleiben als separate Folgeanforderungen gespeichert.
- Intervallprüfung läuft auch bei ausgeschaltetem Sammelversand weiter. Ohne bisherige Reinigung wird ein Raum mit positivem Intervall beim nächsten Termin fällig. Stornierung verschiebt die automatische Fälligkeit um das Intervall, ohne eine Reinigung vorzutäuschen.
- Status und Aufträge liegen in `.storage/dodena_cleaning_manager.<entry_id>`; vor einem Befehl wird der aktive Sammelauftrag gespeichert. Bei Neustart während des Sendens oder einem unklaren Fehler bleibt der Auftrag gesperrt, statt blind erneut zu starten. Entfernen der Integration löscht den Speicher. Es wird keine Migration alter Helfer vorgenommen.
- Ein angenommener Befehl, Rückkehr zur Station oder Zustand `idle` gilt nicht als Reinigungsnachweis. **Version 0.1.3 verlangt eine manuelle oder extern verifizierte Abschlussmeldung.** Ohne diese wird der jeweilige Roboter nicht erneut eingeplant. Bei nicht erreichbarem Roboter bleibt der Auftrag gesperrt; nach Wiederherstellung und sicherem Stillstand kann er aufgelöst werden.
- Reinigungsmodus, Saugstärke und Wassermenge werden nicht geändert. Die Einstellungen der Dreame-Integration/des Roboters gelten. Keine Raumbelegungslogik, Kartenumschaltung oder automatische Auswertung der Reinigungshistorie in dieser Version. Andere Automationen können parallel Roboterbefehle senden; diese Integration koordiniert nur eigene Aufträge.
- Raumgeräte enthalten drei Zeitstempel, drei Binärsensoren, einen Intervallregler und zwei Schaltflächen. Zentral: Warteschlange mit Raum-IDs, aktive Sammelaufträge mit Batch-ID und Status, Versandschalter. Fälligkeit wird mindestens beim stündlichen Prüftermin und bei jeder Datenänderung aktualisiert.
- Raum-IDs bleiben bei Umbenennung stabil. Die Roboter-/Segmentzuordnung eines aktiven Raums lässt sich erst nach Auflösung des Auftrags ändern. Vor Änderungen der Zuordnung den Sammelversand ausschalten und aktive Aufträge abschließen. Löschen einzelner Räume ist noch nicht implementiert. Räume lassen sich durch Entfernen der Roboterzuordnung und Intervall 0 deaktivieren.

## Sammeloptimierung (neu in 0.1.2)

Einstellungen → Geräte & Dienste → DODENA Cleaning Manager → Konfigurieren → **Sammeloptimierung je Roboter**. Mindestens ein Raum muss einem Roboter zugeordnet sein. Die Einstellungen gelten unabhängig pro Roboter; die Raumfläche und abweichende Wartezeit werden in der jeweiligen Raumkonfiguration gepflegt.

| Einstellung | Standard | Wertebereich / Bedeutung |
|---|---:|---|
| Sammeloptimierung aktiv | Ja | Aus = bisheriger Versand aller offenen Räume XX:30 |
| Mindestanzahl Räume | 3 | 1–255 |
| Maximale Wartezeit | 4 h | 1–720 h |
| Mindestfläche | 0 m² | 0–10.000 m²; 0 deaktiviert |
| Maximale Räume pro Auftrag | 0 | 0 unbegrenzt, sonst mindestens Mindestanzahl |
| Dringende Aufträge erlauben | Ja | Freigabe bei Dringlichkeit zum nächsten regulären Termin |
| Vorausschau | 0 h | 0–720 h; 0 deaktiviert |
| Raumfläche | 0 m² | 0–10.000 m²; unbekannte Fläche zählt nicht mit |
| Abweichende Wartezeit pro Raum | 0 h | 0 = Roboterstandard, sonst 1–720 h |

Die Freigabekriterien sind **ODER**-verknüpft: Mindestanzahl, konfigurierte Mindestfläche der wartenden Räume, abgelaufene Wartefrist oder zugelassener dringender Auftrag. Die Wartefrist ist ein Freigabekriterium, keine garantierte Startzeit: Es wird nur XX:30 geprüft, eine volle Stunde nach Fristablauf ist daher möglich; belegte Roboter, Obergrenzen, ausstehende Bestätigung oder Fehler können weiter verzögern. Überfällige Räume haben Vorrang, danach dringende und anschließend die frühesten Fristen. Die Obergrenze gilt für die gesamte tatsächlich ausgewählte Segmentliste. Ein nicht versendeter Raum bleibt in der Warteschlange. Die Mindestfläche bezieht sich auf die wartenden Räume vor Anwendung der Obergrenze, nicht auf eine garantierte gereinigte Fläche.

Vorausschau ergänzt **nur einen bereits freigegebenen Auftrag** um zugeordnete, demnächst fällige Räume mit bestätigter früherer Reinigung und ohne spätere Stornierung. Sie erzeugt keinen eigenständigen Start. Bei abgebrochenem Versand vor dem eigentlichen Befehl werden vorgezogene Räume zurückgesetzt. Nach einem tatsächlich versuchten Befehl gelten sie als reguläre Aufträge und können bei fehlgeschlagener Reinigung erneut eingeplant werden. Das kann bei großem Vorlauf zu häufigeren Raumreinigungen führen.

Beispiel: Küche 08:05, Bad 08:50, Esszimmer 09:40 → ein Befehl um 10:30, sofern keine frühere Freigabe und der Roboter bereit ist. Aufträge für andere Roboter zählen nicht dazu. Wiederholte Anforderungen erhöhen die Raumanzahl nicht. Eine dringende Wiederholungsanforderung stuft den vorhandenen Auftrag hoch und erhält dessen ID und Wartebeginn.

Ziel sind weniger separate Starts und damit weniger potenzielle Moppwaschzyklen. Zwischenwäschen werden weiterhin vom Dreame-Gerät bestimmt. Es werden weder Wasserverbrauch gemessen noch Moppwäsche- oder Reinigungsmoduseinstellungen verändert. Separate Saug- und Wischaufträge sind in dieser Version **nicht** implementiert: `vacuum_clean_segment` akzeptiert keinen direkten `cleaning_mode`-Parameter. Für sichere Moduswechsel müssen zuerst die konkreten Gerätemöglichkeiten überprüft werden.

### Update von 0.1.1

Vor dem Update Home Assistant sichern, den automatischen Versand deaktivieren und aktive Aufträge auflösen. Dateien ersetzen, HA neu starten, Integration nicht löschen. Vorhandene Raum-IDs, Entitäts-IDs, Intervalle, wartende und aktive Aufträge bleiben im bisherigen Speicherformat erhalten. Alte wartende Aufträge werden als nicht dringend behandelt, ihr ursprünglicher Zeitstempel dient als Wartebeginn. Neue Einstellungen verwenden die oben genannten Standardwerte, auch bei vorhandenen Robotern; der zentrale Versandschalter behält seinen gespeicherten Zustand. Für unverändertes bisheriges Verhalten Sammeloptimierung pro Roboter ausschalten. Nach Überprüfung wieder aktivieren.

## Automationsaktionen

Die drei integrationsweiten Aktionen erfordern bei direkten Benutzeraufrufen Administratorrechte; HA-interne Automationen ohne Benutzerkontext bleiben möglich. Raum-Schaltflächen verwenden die normalen HA-Entitätsberechtigungen. `successful_rooms` muss eine Liste sein.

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

## Entwicklung und Prüfungen

Modular: `model.py` (Auftragsmodell), `manager.py` (Speicherung/Koordination), `optimizer.py` (reine Sammelregeln), `adapters/dreame.py` (Herstellerschnittstelle), `config_flow.py` (GUI), Entity-Plattformen.

`python -m unittest discover -s tests -v` prüft das Auftragsmodell, den Optimierer und den Koordinator mit isolierten HA-Testdoubles. Die Ergebnisse und Grenzen stehen in `QUALITY_REPORT.md`. Die Integration benötigt einen echten Home-Assistant-Test; Mindestversion 2026.10.0 ist ein Entwicklungsziel, noch keine verifizierte Laufzeitkompatibilität.

Dreame-Service: https://dv.tasshack.com/guide/services/vacuum-services
Marketplace-Struktur: https://contributors.home-assistant.io/marketplace/guides/integrations/
