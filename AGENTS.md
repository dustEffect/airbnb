# Agent instructions

- Use `CONTEXT.md` for domain terminology and `README.md` for setup and commands.
- `shared/bookings.json`, `checkouts/checkouts.txt`, `profiles/`, and local credentials contain user data; preserve them when testing.
- The default calendar output also writes `docs/index.html`, `docs/bookings-snapshot.json`, and `checkouts/checkouts.txt`. Use temporary paths for tests.
- `docs/` is the published GitHub Pages site; it contains generated calendar assets and ADRs, not a separate documentation framework.
- Calendar changes: reservation codes are intentionally public and enable long-press links to Airbnb; preserve that behavior.
- Reseeding, expired Airbnb sessions, or failed calendar publishing: follow the agent runbook in `scripts/seed-chrome-profile.md`.

## Maintenance matrix

| Change | Also check |
|---|---|
| Airbnb booking fields in `fetch/bookings_extract.py` | `calendars/booking_helpers.py`, `checkouts/checkouts_format.py`, `notifications/snapshot.py`, and their tests |
| Listings in `shared/listing_labels.py` | `calendars/calendar_model.py` row order and colors, `CONTEXT.md`, and calendar, checkout, and notification tests |
| Calendar or PWA rendering in `calendars/html_export.py` or `shared/pwa.py` | `calendars/tests/test_html_export.py`, `docs/sw.js`, and `docs/manifest.webmanifest` |
| Snapshot or notification format in `notifications/` | `calendars/main.py`, `.github/workflows/notify-bookings.yml`, relevant tests, and `docs/adr/0002-booking-push-notifications.md` |
| Publishing or reseeding in `.github/workflows/` or `scripts/` | `README.md`, `scripts/seed-chrome-profile.md`, and `docs/adr/` where applicable |

## Done means

- Run `.venv/bin/python -m pytest`.
- A behavior change includes a test that fails without the change.

## Never merges without a human

A person has to have **read this diff** before it lands. Telling an agent "merge it when you're done" is
approving a goal, not this change — so it does not count for anything on this list. Everywhere else it counts
fine, which is the point of having a list.

- Changes to `.github/workflows/publish-calendar.yml` or `.github/workflows/seed-chrome-profile.yml`.
- Changes to `scripts/reseed-chrome-profile.sh` or `scripts/seed-chrome-profile-local.sh`.
