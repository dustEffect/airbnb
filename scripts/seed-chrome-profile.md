# Reseed Chrome profile for GitHub Actions

> Maintainer docs for `scripts/reseed-chrome-profile.sh` and `scripts/seed-chrome-profile-local.sh`. Not published on GitHub Pages (`docs/` is only the calendar site).

GitHub Actions cannot complete Airbnb **2FA** on its own. This project stores an **encrypted, logged-in Linux Chrome profile** in the Actions cache so `publish-calendar.yml` can open the multicalendar headlessly.

Use this guide when:

- Setting up CI for the first time
- `publish-calendar.yml` fails because Airbnb logged out or the session expired
- You changed your Airbnb password or revoked browser sessions

For normal calendar updates you only need:

```bash
gh workflow run publish-calendar.yml --repo dustEffect/airbnb
```

You do **not** need to reseed for every HTML refresh.

---

## Agent runbook: diagnose and reseed

1. **Diagnose.** Check recent runs with `gh run list --repo dustEffect/airbnb --workflow publish-calendar.yml --limit 10`. Inspect the failing step with `gh run view <run-id> --repo dustEffect/airbnb --log-failed`. A multicalendar timeout can indicate an expired session, but check the failure before deciding to reseed. Avoid copying booking details or credentials from logs into chat.
2. **Confirm the risk and side effects.** Read [Security](#security) and explain the encrypted public release and cache exposure to the user before requesting approval to reseed. The local login uses and changes `profiles/calendar-airbnb` and can overwrite `shared/bookings.json`; the publish workflow can commit generated calendar data. Preserve existing local data and ask before overwriting it.
3. **Prepare the interactive login.** Confirm Docker is running, `gh` is authenticated, and `credentials.local.env` exists without reading its contents. Run `./scripts/reseed-chrome-profile.sh --preflight` only after explaining that it can restart XQuartz and change display settings. If XQuartz is missing, let the user approve and complete installation. A preflight display failure can need the [XQuartz troubleshooting](#authorization-required-but-no-authorization-protocol-specified); avoid leaving broad X11 access enabled.
4. **Reseed.** Use `./scripts/reseed-chrome-profile.sh` in a visible interactive terminal. If the agent cannot provide a TTY, ask the user to run it there rather than bypassing the script's TTY check. Tell the user to complete any Airbnb verification directly in the visible Chrome window; never request a password or one-time code in chat. Login screens can change, and an email code may be required instead of a password.
5. **Verify and clean up.** Confirm the seed and publish runs triggered for this attempt succeeded and that the temporary release no longer exists. The script removes the release on exit, including when a workflow fails. A successful Pages status is not proof that the live page contains the latest calendar; report whether the live content was checked. Follow [XQuartz cleanup](#xquartz-cleanup) after the reseed.

Do not sync, rebase, or discard local changes as part of reseeding without the user's explicit request. A successful reseed does not remove old plaintext caches or revoke previously exposed sessions.

---

## One-command reseed (recommended)

**Security warning:** This repository is public. The temporary release is
publicly downloadable while it exists, but its profile archive is encrypted.
The Actions cache also holds ciphertext; old plaintext caches and previously
exposed sessions remain a risk. See [Security](#security) before reseeding.

### Set the archive encryption key once

Create a 32-byte key, add it as a repository secret, and keep it in the shell
while reseeding. Save the key in a password manager: GitHub will not show it
again, and local reseeds need the same key. If you lose it, create a new key
and update the repository secret before reseeding. Do not share or commit it:

```bash
export PROFILE_ENCRYPTION_KEY="$(openssl rand -base64 32)"
printf '%s' "$PROFILE_ENCRYPTION_KEY" | gh secret set PROFILE_ENCRYPTION_KEY --repo dustEffect/airbnb
```

From the repo root, in an **interactive terminal** (Terminal.app or the Cursor integrated terminal — not a background task), with Docker Desktop running and `gh` authenticated:

```bash
./scripts/reseed-chrome-profile.sh
```

Optional: verify prerequisites and Docker → XQuartz display forwarding before the full flow (~15 s):

```bash
./scripts/reseed-chrome-profile.sh --preflight
```

That script:

1. Opens Linux Chrome in Docker on your Mac (you complete login + 2FA)
2. Packages and encrypts `profiles/calendar-airbnb`, then uploads the ciphertext to a **temporary** GitHub release
3. Runs the `Seed Chrome profile cache` workflow (copies ciphertext into Actions cache)
4. Runs `publish-calendar.yml` to verify CI can use the profile
5. **Deletes** the public release (contains only the encrypted archive)

Options:

```bash
./scripts/reseed-chrome-profile.sh --local-only    # Docker login + upload only
./scripts/reseed-chrome-profile.sh --ci-only       # CI steps only (release already uploaded)
./scripts/reseed-chrome-profile.sh --skip-fetch    # seed cache only, skip calendar publish
./scripts/reseed-chrome-profile.sh --skip-cleanup  # keep release (not recommended)
./scripts/reseed-chrome-profile.sh --preflight     # check Docker, gh, XQuartz display only
```

Override repo: `GITHUB_REPOSITORY=owner/repo ./scripts/reseed-chrome-profile.sh`

---

## Before you run

Quick checklist (all must pass):

| Check | How |
|-------|-----|
| Docker Desktop running | `docker info` |
| `gh` logged in | `gh auth status` |
| Airbnb credentials | `credentials.local.env` exists |
| XQuartz installed | `test -x /opt/X11/bin/xhost` |
| Interactive terminal | Run `./scripts/reseed-chrome-profile.sh` directly — do **not** pipe to `tee` or run from a non-TTY automation context for step 1 |

The login step opens a **Linux Chrome window** on your Mac via XQuartz. Complete Airbnb login and 2FA there, then wait for the browser to close on its own.

If XQuartz was just installed or updated, **log out and back in** once before the first reseed.

### XQuartz cleanup

On the maintainer's Mac, installing XQuartz is required for the local login;
uninstalling it after the reseed is recommended. Confirm before closing other
X11 applications, then use the [official uninstall instructions](https://www.xquartz.org/FAQs.html#uninstall-xquartz-28-and-later).
Reinstall XQuartz before the next reseed. Removing it does not affect the
GitHub Actions runner.

---

## Prerequisites (macOS)

Install the prerequisites:

| Tool | Purpose | Install |
|------|---------|---------|
| Docker Desktop | Run Linux Chrome | [docker.com](https://www.docker.com/products/docker-desktop/) |
| XQuartz | Show Docker Chrome on your screen | `brew install --cask xquartz` then **log out and back in** |
| GitHub CLI | Upload archive and trigger workflows | `brew install gh` then `gh auth login` |
| `credentials.local.env` | Airbnb email/password for the browser | `cp credentials.local.env.example credentials.local.env` |

GitHub repository secrets:

- `AIRBNB_EMAIL`
- `AIRBNB_PASSWORD`
- `PROFILE_ENCRYPTION_KEY` — the base64-encoded 32-byte key from the setup above

---

## What happens under the hood

```
┌─────────────────────────────────────────────────────────────────┐
│ Your Mac                                                         │
│  ./scripts/reseed-chrome-profile.sh                              │
│    → Docker (linux/amd64) + Playwright Chrome + --gui            │
│    → you log in to Airbnb + complete 2FA                         │
│    → profiles/calendar-airbnb/  (Linux Chrome user data)         │
│    → encrypted archive → temporary GitHub release                │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│ GitHub Actions                                                   │
│  seed-chrome-profile.yml                                         │
│    → download release → validate → cache encrypted profile       │
│  publish-calendar.yml (optional verification)                    │
│    → decrypt profile → fetch → encrypt updated profile → cache   │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
                    Delete chrome-profile-seed release
                    (profile stays in Actions cache only)
```

Why **Linux** Chrome in Docker? CI runs on `ubuntu-latest`. A macOS Chrome profile is not portable to Linux.

Why **linux/amd64** on Apple Silicon? Playwright’s Google Chrome build is not available for Linux ARM64.

---

## Manual step-by-step

If you prefer to run each step yourself:

### 1. Local login and upload

```bash
./scripts/seed-chrome-profile-local.sh
```

A Chrome window opens inside Docker. Log into Airbnb and finish 2FA. When the browser closes, the script encrypts the profile and uploads `chrome-profile.tar.gz.enc` to the `chrome-profile-seed` release.

### 2. Seed Actions cache

```bash
gh workflow run seed-chrome-profile.yml --repo dustEffect/airbnb
gh run watch --repo dustEffect/airbnb "$(gh run list --repo dustEffect/airbnb --workflow seed-chrome-profile.yml --limit 1 --json databaseId --jq '.[0].databaseId')"
```

### 3. Verify with a fetch (optional but recommended)

```bash
gh workflow run publish-calendar.yml --repo dustEffect/airbnb
gh run watch --repo dustEffect/airbnb "$(gh run list --repo dustEffect/airbnb --workflow publish-calendar.yml --limit 1 --json databaseId --jq '.[0].databaseId')"
```

### 4. Delete the release (cleanup)

The release contains the encrypted profile archive. Delete it after the seed workflow succeeds:

```bash
gh release delete chrome-profile-seed --repo dustEffect/airbnb --yes
```

---

## Security

- The seed archive contains a **logged-in browser session** and is encrypted with AES-GCM. The public release asset is downloadable, but the contents require `PROFILE_ENCRYPTION_KEY` to decrypt. Keep that key private; anyone who gets both the asset and key can access the Airbnb session until it expires.
- The reseed script deletes the release when it exits, including after a workflow failure. Before login starts, it removes an older unencrypted `chrome-profile.tar.gz` release asset. Deletion cannot undo an earlier download, so any previously exposed session may need to be revoked and reseeded.
- The cache contains encrypted profiles under `airbnb-chrome-profile-encrypted-v1-`. The publishing workflow decrypts the profile on its runner and encrypts the updated profile before saving it. The key must remain secret; do not expose it to untrusted workflows or code. GitHub warns that pull requests from forks can access base-branch caches; see the [dependency caching security guidance](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching).
- Earlier `airbnb-chrome-profile-` caches contain plaintext sessions. This change does not delete them or undo any prior exposure. After deploying both workflows, reseed to create the encrypted cache and verify publishing before removing the old caches. Revoke exposed Airbnb sessions and reseed again to replace them; coordinate this with the maintainer to avoid breaking authentication.
- If the encrypted cache expires or is evicted, publishing fails with a reseed instruction. Rotating or losing the encryption key also requires reseeding.
- Never commit `profiles/`, `chrome-profile.tar.gz`, or `chrome-profile.tar.gz.enc` (all are gitignored).

---

## Troubleshooting

### `the input device is not a TTY`

Docker needs a pseudo-terminal for the login container. Run the reseed in **Terminal.app** or the Cursor **integrated terminal**:

```bash
cd /path/to/airbnb
./scripts/reseed-chrome-profile.sh
```

Do not run step 1 from a background job or a tool that cannot allocate a TTY. If you already uploaded the profile (`--local-only`), finish with:

```bash
./scripts/reseed-chrome-profile.sh --ci-only
```

### `Authorization required, but no authorization protocol specified`

XQuartz is running but Docker is not allowed to connect yet. After a restart,
display setup can race the new XQuartz instance; rerun the preflight once it
is ready. The commands below disable X11 access control with `xhost +`, allowing
other clients to connect to the display. Use them only with the user's
approval and restore access control with `xhost -` when finished:

```bash
open -a XQuartz
sleep 2
export DISPLAY=:0
/opt/X11/bin/xhost +localhost
/opt/X11/bin/xhost +
```

Also confirm XQuartz → **Settings → Security** → **Allow connections from network clients** is enabled, then quit and reopen XQuartz if needed.

Verify display forwarding before the full reseed:

```bash
./scripts/reseed-chrome-profile.sh --preflight
```

You should see `Docker → XQuartz display: OK`.

### `xhost: command not found`

XQuartz is installed but `/opt/X11/bin` is not on `PATH` yet. Open a **new terminal** or run:

```bash
export PATH="/opt/X11/bin:$PATH"
```

### `unable to open display` / headed browser without XServer

1. Run the **Authorization required** fix in the section above.
2. Ensure TCP is enabled (the script sets this automatically):

   ```bash
   defaults write org.xquartz.X11 nolisten_tcp -bool false
   ```

   Then quit and reopen XQuartz, or rerun the script (it restarts XQuartz for you).

3. In XQuartz → **Settings → Security**, enable **Allow connections from network clients**.
4. Confirm port 6000 is listening: `lsof -iTCP:6000 -sTCP:LISTEN`
5. If it still fails after a fresh XQuartz install, **log out and back in** once.

### `ERROR: not supported on Linux Arm64`

You are on Apple Silicon and Docker pulled an ARM image. The script forces `--platform linux/amd64`; make sure you run the current version of `seed-chrome-profile-local.sh`.

### `Cache save failed` in publish-calendar.yml

Investigate a failed cache save: the next publish may use an older profile. Each run saves the encrypted profile under a unique `airbnb-chrome-profile-encrypted-v1-<run_id>-<attempt>` key.

### CI still cannot log in after reseeding

- Confirm `seed-chrome-profile.yml` succeeded and the encrypted profile was cached.
- Confirm `AIRBNB_EMAIL` / `AIRBNB_PASSWORD` secrets are set on the repo.
- Reseed again; Airbnb may have invalidated the session during upload.

### `chrome-profile-seed` git tag remains after cleanup

`gh release delete` removes the release assets but may leave the tag. That is harmless. Delete manually if you want:

```bash
gh api -X DELETE "repos/dustEffect/airbnb/git/refs/tags/chrome-profile-seed"
```

---

## Day-to-day operations

| Task | Command |
|------|---------|
| Refresh calendar (normal) | `gh workflow run publish-calendar.yml --repo dustEffect/airbnb` |
| Reseed Chrome session | `./scripts/reseed-chrome-profile.sh` |
| Check reseed prerequisites | `./scripts/reseed-chrome-profile.sh --preflight` |
| Local HTML preview | `./calendar.sh` |

The scheduled `publish-calendar.yml` cron (05:00, 11:00, 17:00, 23:00 Lisbon / 04:00, 10:00, 16:00, 22:00 UTC) uses the cached profile automatically.
