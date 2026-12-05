# Prüfprotokoll / Quality report — 0.1.1

## Basis und Vorgehen

Ausgangsbasis: bereitgestelltes ZIP `dodena_cleaning_manager_v0.1.0.zip`. Vor Änderungen wurden sämtliche ursprünglichen Quellmodule, Konfigurationen, Übersetzungen, README und Tests gelesen. Ziel ist eine gezielte Wartung, kein Funktionsumbau. Keine Änderung der Domain, Entitäts-IDs, Raum-IDs, gespeicherten Datenstruktur oder Dreame-Adapter-Schnittstelle.

Die gewünschte Temperatur 0,1 diente als Orientierung für konservatives Vorgehen; ein Modellparameter wurde nicht gesetzt oder gemessen.

## Befunde und gezielte Korrekturen

| Baustein | Befund vor Änderung | Korrektur / zweite Prüfung |
| --- | --- | --- |
| `manager.py` | Verzögerte Zeittrigger und mehrfach eingehende Slots nicht streng begrenzt; Zustand nur vor Speichervorgang geprüft | Absolute Slot-Vergleiche, Prüfung der aktuellen Minute und erneute Freigabe vor Geräteaktion; Tests für Wiederholung, parallele Trigger, Sommerzeitfaltung, verspätete Aufrufe und Zustandswechsel |
| `manager.py` | HA Store kann Schreibfehler intern abfangen und beim Shutdown verzögert schreiben | Atomare Schreibvorgänge, Rücklesen und Vergleich, Abbruch beim Shutdown; Tests vor/nach Geräteaktion und Neustart |
| `manager.py` | Doppelte Segment-ID wurde nur in der aktuellen Warteschlange gesucht | Prüfung aller dem Roboter zugeordneten Räume; Test mit nicht wartendem Duplikat |
| `manager.py`, `config_flow.py` | Aktive Raumzuordnungen konnten geändert werden; Reload-Fenster konnte alte Zuordnung verwenden | Aktive Zuordnung sperren und aktuelle Konfiguration vor Versand prüfen; Koordinator-Test für geänderte Zuordnung; echter GUI-Test ausstehend |
| `__init__.py`, neues `services.py` | Aktionsregistrierung war an geladene Instanz gebunden; integrationsweite Befehle ohne explizite Benutzerprüfung | Einmalige Registrierung, genau eine geladene Instanz, HA-Admin-Registrierung, strikte Liste für Abschluss; Dokumentations-/Quellcodeprüfung, HA-Authentifizierungstest ausstehend |
| `__init__.py` | Scheduler konnte während Entladen der Plattformen noch auslösen | Koordinator vor Plattformen stoppen und bei fehlgeschlagenem Entladen wieder starten; Stop-Verhalten mit Testdoubles geprüft |
| `manager.py` | Ungültige Intervalltypen nicht sauber abgefangen | Typ-/Bereichsprüfung und Regressionstest |
| Manifest, README, Übersetzungen | Version und Fehlermeldung müssen konsistent sein | Nur notwendige Metadaten-/Textänderungen |

## Erster Crosscheck und erneute Prüfung

- 13 ursprüngliche Modelltests bestanden unverändert.
- 20 zusätzliche Koordinator-Tests mit isolierten Home-Assistant-Testdoubles bestanden (33 insgesamt).
- Ein lokaler Hilfsskript-Syntaxfehler beim Erweitern der Tests wurde korrigiert; abschließende Tests prüfen den tatsächlich gepackten Stand.
- Die reale HA-Storage-Implementierung wurde zusätzlich geprüft: protokollierte `WriteError` werden nicht zwingend an den Aufrufer weitergereicht. Deshalb wurde nach dem ersten Review die Rückleseprüfung ergänzt und mit simulierten stillen Schreibfehlern vor Reservierung, bei Reservierung und nach Geräteaktion geprüft.
- Python-Syntax/AST, JSON, YAML, Übersetzungsschlüssel und Archivintegrität werden abschließend lokal geprüft.
- Vergleich mit dem originalen ZIP: 13 von 20 ursprünglichen Dateien sind bytegenau unverändert (inkl. Modell, Dreame-Adapter, aller Entity-Plattformen, HACS-Metadaten und ursprünglicher Tests).

## Referenzen der API-Prüfung

- https://dv.tasshack.com/guide/services/vacuum-services
- https://contributors.home-assistant.io/core/integrations/actions/
- https://contributors.home-assistant.io/core/integrations/options-flow/
- https://raw.githubusercontent.com/home-assistant/core/dev/homeassistant/helpers/storage.py
- https://raw.githubusercontent.com/home-assistant/core/dev/homeassistant/helpers/event.py
- https://raw.githubusercontent.com/home-assistant/core/dev/homeassistant/helpers/service.py

Quellcode der HA-Entwicklungsversion ist eine Referenz, kein Nachweis der Laufzeitkompatibilität mit jeder veröffentlichten HA-Version.

## Offene Prüfungen / Freigabegrenzen

Kein installiertes Home Assistant oder physischer Dreame-Roboter in der Testumgebung. Die 33 Tests ersetzen weder HA-Integrationstests noch HACS-/Marketplace-Validierung, echte Datenträger-Ausfalltests, eine umfassende Sicherheitsprüfung oder reale Robotertests. Autorisierungsintegration und GUI-Optionsflow wurden statisch gegen die HA-API geprüft, nicht in der HA-Laufzeit ausgeführt. Speichern und Lesen werden mit Testdoubles simuliert. Externe Befehle und Kartenwechsel können nicht ausgeschlossen werden. Keine automatische Erfolgserkennung; manuell bzw. extern verifizierter Abschluss bleibt erforderlich. Bei Neuinstallation bleibt Versand ausgeschaltet, bei Upgrade wird der bisherige Schalterzustand wiederhergestellt.

**Vor Freigabe:** Backup erstellen; bestehende Entitäten und gespeicherte Aufträge prüfen; mit deaktiviertem Versand Raumzuordnungen testen; einen Sammelauftrag für zwei Segmente auf derselben Karte beobachten; Neustart bei wartendem und aktivem Auftrag prüfen; Abschluss bewusst bestätigen; nicht administrativen Aktionsaufruf verifizieren. Keine automatische Freigabe ohne diese Prüfungen.
