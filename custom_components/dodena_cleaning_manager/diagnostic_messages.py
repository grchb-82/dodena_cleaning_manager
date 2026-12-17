"""Readable diagnostics alongside stable machine-readable error codes."""

from .completion import MOP_CHANGE_WAIT


GERMAN = {
    'mop_assignment_unavailable': 'Moppart oder aktive Dreame-Karte für den Raum ist nicht verfügbar.',
    'mop_sequence_not_confirmed': 'Mopp-Reinigungsreihenfolge konnte nicht sicher bestätigt werden.',
    'immediate_interruption_failed': 'Abbruch oder Rückkehr zur Station nicht bestätigt. Sofortauftrag bleibt vorgemerkt.',
    'profile_preparation_failed': 'Raumprofil konnte nicht vorbereitet werden.',
    'profile_rooms_excluded': 'Nicht ausführbare Räume bleiben in der Warteliste.',
    'profile_not_confirmed': 'Raumparameter wurden nicht bestätigt.',
    'profile_timeout': 'Zeitüberschreitung bei der Profilvorbereitung.',
    'route_not_applicable': 'Reinigungsroute ist in diesem Modus nicht verfügbar und wurde ausgelassen.',
    'robot_not_ready': 'Roboter ist nicht startbereit.',
    'map_mismatch': 'Aktive Karte oder Raumzuordnung stimmt nicht überein.',
    'room_timing_closed': 'Raumzeitfenster oder Wiederholungswartezeit ist gesperrt.',
    'blocked_by_door': 'Raum durch geschlossene Tür blockiert.',
    'blocked_by_obstacle': 'Raum durch Hindernis blockiert.',
    'blocked': 'Raum blockiert.',
    'skipped': 'Raum übersprungen.',
    'completion_unconfirmed': 'Auftragsabschluss nicht nachweisbar. Unbestätigte Räume wurden erneut eingereiht.',
    'manual_not_confirmed': 'Reinigung bei manueller Auswertung nicht bestätigt.',
    'not_completed': 'Reinigung nicht abgeschlossen.',
    'conflicting_room_outcome': 'Neue Abschlussdaten widersprechen einem bereits verbuchten Raumergebnis.',
    'none': 'Erfolgreich gereinigt.',
    'outside_window': 'Das erlaubte Reinigungszeitfenster ist geschlossen.',
    'dispatch_minute_expired': 'Die automatische Versandminute ist abgelaufen.',
    'telemetry_changed': 'Roboterdaten haben sich während der Vorbereitung verändert.',
    'dispatch_uncertain': 'Befehlsversand unklar; Reinigungsverlauf wird abgeglichen.',
    'dreame_signature_incompatible': 'Dreame-Schnittstelle inkompatibel. Dreame aktualisieren; automatische Wiederholung vorübergehend gesperrt.',
    'invalid_segments': 'Ungültige Raumsegment-IDs.',
    'invalid_profile': 'Ungültiges Raumprofil.',
    'invalid_policy': 'Ungültige Sammelregeln.',
    'duplicate_mapping': 'Mehrdeutige Raumzuordnung.',
    'no_assignment': 'Kein Roboter zugeordnet.',
    'configuration_changed': 'Konfiguration wurde während der Vorbereitung geändert.',
    'home_assistant_stopping': 'Home Assistant wird beendet.',
    'guard_failed': 'Sicherheitsprüfung vor dem Start fehlgeschlagen.',
    'restart_during_batch': 'Startnachweis nach Neustart fehlt oder war bereits ungültig; manuell prüfen.',
    'recovery_pending': 'Gespeicherte Auftragsnachweise werden nach dem Neustart abgeglichen.',
    'waiting_for_telemetry': 'Warte auf verfügbare Roboterdaten.',
    'waiting_for_fresh_history': 'Warte auf einen neuen passenden Reinigungsverlauf.',
    'waiting_for_terminal_idle': 'Warte auf das Ende der Roboter- oder Stationsaktivität.',
    'undocked_completion_stalled': 'Roboter steht außerhalb der Station ohne Reinigungsfortschritt. Einfahrt oder Moppwechsel prüfen. Auftrag bleibt aus Sicherheitsgründen reserviert.',
    'completion_telemetry_stalled': 'Abschlussdaten ändern sich nicht. Der Auftrag bleibt reserviert.',
    MOP_CHANGE_WAIT: 'Warte auf das Ende des Moppwechsels.',
    'waiting_for_recharge': 'Zwischenladung während eines laufenden Reinigungsauftrags.',
    'waiting_for_cleaning_count': 'Warte auf den aktualisierten Reinigungszähler.',
    'waiting_for_robot_error_clear': 'Roboter oder Station meldet einen aktuellen Fehler; Verlauf noch nicht abschließend bewertet.',
    'waiting_for_completed_task_status': 'Warte auf den Abschlussstatus des Roboters.',
    'no_usable_baseline': 'Vor dem Start waren keine eindeutigen Vergleichsdaten verfügbar.',
    'map_counter_or_availability_changed': 'Karte oder Reinigungszähler passen nicht zum Auftrag.',
    'non_room_task': 'Eine andere Reinigungsart wurde beobachtet.',
    'non_room_history': 'Der Reinigungsverlauf enthält keine Raumreinigung.',
    'different_active_segments': 'Aktive Räume stimmen nicht mit dem Auftrag überein.',
    'unexpected_room_result': 'Abschlussdaten enthalten unerwartete Räume.',
    'ambiguous_history': 'Mehrere neue Reinigungseinträge; Zuordnung nicht eindeutig.',
    'missing_history_task_type': 'Reinigungsart im Verlauf fehlt.',
    'no_observed_matching_start': 'Kein passender Reinigungsstart beobachtet.',
    'invalid_history_result': 'Ungültiger Abschlussstatus im Reinigungsverlauf.',
    'history_map_mismatch': 'Karte des Reinigungsverlaufs stimmt nicht überein.',
    'invalid_blocked_rooms': 'Angaben zu blockierten Räumen sind ungültig.',
    'unexpected_blocked_rooms': 'Blockierte Räume passen nicht zum Auftrag.',
    'insufficient_room_evidence': 'Abschluss nicht für alle Räume nachweisbar.',
    'interrupted_or_error': 'Reinigung unterbrochen oder Roboter meldet einen Fehler.',
    'conflicting_completion_event': 'Widersprüchliche Abschlussereignisse.',
    'invalid_evidence': 'Gespeicherte Auftragsnachweise sind ungültig; manuell prüfen.',
    'invalid_command_timestamp': 'Ungültiger Zeitpunkt des Reinigungsbefehls.',
    'future_history_timestamp': 'Zeitstempel des Reinigungsverlaufs liegt in der Zukunft.',
}


def describe(issue, language):
    code = issue.get('code', '')
    detail = issue.get('detail', '')
    german = str(language).lower().startswith('de')
    if code == 'completion_telemetry_stalled' and (issue.get('telemetry') or {}).get('review') == MOP_CHANGE_WAIT:
        return ('Der Moppwechselstatus ändert sich nicht. Der Auftrag bleibt reserviert.' if german
                else 'The mop-change status stopped updating. The job remains reserved.')
    if not german:
        if code == 'undocked_completion_stalled':
            return 'Robot is idle away from the dock without cleaning progress. Check docking or the mop changer. The job remains reserved for safety.'
        if code == 'completion_unconfirmed':
            return 'Cleaning completion unverified. Unconfirmed rooms were requeued.'
        if code == 'completion_telemetry_stalled':
            return 'Completion data stopped updating. The job remains reserved.'
        return detail or code.replace('_', ' ').capitalize()
    if code == 'profile_preparation_failed':
        if 'Enable Dreame customized cleaning' in detail:
            return 'Individuelle Raumreinigung in Dreame einschalten.'
        if 'Room setting unavailable' in detail:
            return 'Die gewünschte Raumeinstellung ist derzeit nicht verfügbar.'
        if 'Unsupported room option' in detail:
            return 'Der Roboter unterstützt die gewünschte Option in diesem Modus nicht.'
        if 'Missing room entity' in detail:
            return 'Die erforderliche Dreame-Raumentität fehlt.'
    return GERMAN.get(code, code.replace('_', ' '))
