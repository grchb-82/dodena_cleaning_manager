# DODENA Cleaning Manager

Version **0.1.1 – experimentelle Erstversion**. Eigenständige Auftragsverwaltung für Home Assistant. Keine Cloud-Zugangsdaten und keine YAML-Helfer nötig.

## Installation

1. Den Inhalt dieses Repositorys nach GitHub in ein eigenes Repository `dodena_cleaning_manager` hochladen, oder den Ordner `custom_components/dodena_cleaning_manager` direkt unter `/config/custom_components/` kopieren. Für den Marketplace ist ein veröffentlichter GitHub-Link erforderlich; eine Katalogfreigabe liegt nicht vor.
2. Home Assistant neu starten. Einstellungen → Geräte & Dienste → Integration hinzufügen → DODENA Cleaning Manager.
3. Optional die neun vorbereiteten Räume anlegen. Über Konfigurieren Räume hinzufügen/bearbeiten. Pro Raum Dreame-`vacuum`-Entität und Segment-ID eintragen. Segment 0 ohne Roboter bedeutet nicht zugeordnet.
4. **Alle Segmente eines Roboters müssen auf derselben aktiven Karte liegen.** Mehrere Karten pro Roboter, Kartenwechsel und automatische Kartenvalidierung sind in 0.1.1 nicht implementiert. Segment-IDs in der Dreame-Integration prüfen. Matter wird noch nicht unterstützt.
5. Unter den Raumgeräten die Reinigungsintervalle (0–720 h, 0 deaktiviert) setzen und bei Bedarf Aufträge anfordern. Anfangs sind Intervalle und Sammelversand deaktiviert. Erst nach geprüfter Zuordnung den zentralen Schalter für automatischen Sammelversand einschalten.

## Verhalten

- Jede lokale halbe Stunde (XX:30): fällige Räume sammeln und maximal einen Segmentbefehl pro zugeordnetem, verfügbarem Dreame-Roboter versenden. Bei belegtem Roboter bis zur nächsten Stunde warten. Kein automatischer Nachholstart außerhalb der Minute XX:30. Vor jedem Befehl wird das Zeitfenster und der Roboterstatus erneut geprüft; bei Ablauf des Fensters bleiben weitere Aufträge offen. Bei der Zeitumstellung werden die beiden 02:30-Zeitpunkte mit unterschiedlichem UTC-Offset als getrennte Stunden behandelt.
- Manuelle Anforderungen sammeln sich sofort; kein direkter Start. Mehrfache wartende Anforderungen pro Raum werden zusammengefasst. Neue Anforderungen während eines aktiven Auftrags bleiben als separate Folgeanforderungen gespeichert.
- Intervallprüfung läuft auch bei ausgeschaltetem Sammelversand weiter. Ohne bisherige Reinigung wird ein Raum mit positivem Intervall beim nächsten Termin fällig. Stornierung verschiebt die automatische Fälligkeit um das Intervall, ohne eine Reinigung vorzutäuschen.
- Status und Aufträge liegen in `.storage/dodena_cleaning_manager.<entry_id>`; vor einem Befehl wird der aktive Sammelauftrag gespeichert. Bei Neustart während des Sendens oder einem unklaren Fehler bleibt der Auftrag gesperrt, statt blind erneut zu starten. Entfernen der Integration löscht den Speicher. Es wird keine Migration alter Helfer vorgenommen.
- Ein angenommener Befehl, Rückkehr zur Station oder Zustand `idle` gilt nicht als Reinigungsnachweis. **Version 0.1.1 verlangt eine manuelle oder extern verifizierte Abschlussmeldung.** Ohne diese wird der jeweilige Roboter nicht erneut eingeplant. Bei nicht erreichbarem Roboter bleibt der Auftrag gesperrt; nach Wiederherstellung und sicherem Stillstand kann er aufgelöst werden.
- Reinigungsmodus, Saugstärke und Wassermenge werden nicht geändert. Die Einstellungen der Dreame-Integration/des Roboters gelten. Keine Raumbelegungslogik, Kartenumschaltung oder automatische Auswertung der Reinigungshistorie in dieser Version. Andere Automationen können parallel Roboterbefehle senden; diese Integration koordiniert nur eigene Aufträge.
- Raumgeräte enthalten drei Zeitstempel, drei Binärsensoren, einen Intervallregler und zwei Schaltflächen. Zentral: Warteschlange mit Raum-IDs, aktive Sammelaufträge mit Batch-ID und Status, Versandschalter. Fälligkeit wird mindestens beim stündlichen Prüftermin und bei jeder Datenänderung aktualisiert.
- Raum-IDs bleiben bei Umbenennung stabil. Die Roboter-/Segmentzuordnung eines aktiven Raums lässt sich erst nach Auflösung des Auftrags ändern. Vor Änderungen der Zuordnung den Sammelversand ausschalten und aktive Aufträge abschließen. Löschen einzelner Räume ist noch nicht implementiert. Räume lassen sich durch Entfernen der Roboterzuordnung und Intervall 0 deaktivieren.

## Automationsaktionen

Die drei integrationsweiten Aktionen erfordern bei direkten Benutzeraufrufen Administratorrechte; HA-interne Automationen ohne Benutzerkontext bleiben möglich. Raum-Schaltflächen verwenden die normalen HA-Entitätsberechtigungen. `successful_rooms` muss eine Liste sein.

```yaml
action: dodena_cleaning_manager.request_cleaning
data:
  room: kuche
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

Modular: `model.py` (Auftragsmodell), `manager.py` (Speicherung/Koordination), `adapters/dreame.py` (Herstellerschnittstelle), `config_flow.py` (GUI), Entity-Plattformen.

`python -m unittest discover -s tests -v` prüft das Auftragsmodell und den Koordinator mit isolierten HA-Testdoubles. Die Ergebnisse und Grenzen stehen in `QUALITY_REPORT.md`. Die Integration benötigt einen echten Home-Assistant-Test; Mindestversion 2026.10.0 ist ein Entwicklungsziel, noch keine verifizierte Laufzeitkompatibilität.

Dreame-Service: https://dv.tasshack.com/guide/services/vacuum-services
Marketplace-Struktur: https://contributors.home-assistant.io/marketplace/guides/integrations/
