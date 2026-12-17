"""Classify the known Dreame pre-call signature error without guessing delivery."""
from datetime import timedelta
from .completion import aware_time

RETRY_DELAY = timedelta(hours=6)


def signature_rejected(exc):
    return (type(exc) is TypeError and str(exc) ==
            "DreameVacuumDevice.clean_segment() got an unexpected keyword argument 'water_stain_cleaning'")


def retry_allowed(issue, now):
    if issue.get('code') != 'dreame_signature_incompatible':
        return True
    at, current = aware_time(issue.get('at')), aware_time(now)
    return at is not None and current is not None and current - at >= RETRY_DELAY
