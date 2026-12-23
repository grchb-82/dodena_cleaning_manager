# Commit title

Fix NFC retries for suspended priority cleaning requests

# Commit notes

- Rearm failed, unsent priority requests on a fresh priority NFC scan while retaining the original queue position and cleaning profile.
- Deduplicate scans of an already queued request and reject scans issued before the recorded start failure.
- Recheck robot readiness, door access and cleaning profile before dispatch; suspend the request again if preparation fails.
