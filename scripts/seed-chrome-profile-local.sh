#!/usr/bin/env bash
# Create a Linux Chrome profile (login + 2FA in Docker) and upload it for the seed workflow.
#
# Usually run via the full orchestrator:
#   ./scripts/reseed-chrome-profile.sh
#
# Options:
#   --preflight      Verify Docker, credentials, and XQuartz display; then exit
# Full documentation: scripts/seed-chrome-profile.md
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO="${GITHUB_REPOSITORY:-dustEffect/airbnb}"
ARCHIVE="$ROOT/chrome-profile.tar.gz.enc"
PLAYWRIGHT_IMAGE="${PLAYWRIGHT_IMAGE:-mcr.microsoft.com/playwright:v1.49.0-jammy}"

PREFLIGHT_ONLY=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --preflight) PREFLIGHT_ONLY=1 ;;
    -h|--help)
      echo "Usage: $0 [--preflight]"
      echo "See scripts/seed-chrome-profile.md"
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 1
      ;;
  esac
  shift
done

cd "$ROOT"

if [[ "$PREFLIGHT_ONLY" -eq 0 && -z "${PROFILE_ENCRYPTION_KEY:-}" ]]; then
  echo "Missing PROFILE_ENCRYPTION_KEY. See scripts/seed-chrome-profile.md." >&2
  exit 1
fi

if [[ ! -f credentials.local.env ]]; then
  echo "Missing credentials.local.env — copy from credentials.local.env.example first." >&2
  exit 1
fi

if ! command -v docker >/dev/null; then
  echo "Docker is required. Install Docker Desktop and try again." >&2
  exit 1
fi

if ! docker info >/dev/null 2>&1; then
  echo "Docker daemon is not running. Start Docker Desktop and try again." >&2
  exit 1
fi

if [[ "$PREFLIGHT_ONLY" -eq 0 ]]; then
  if [[ ! -t 0 ]]; then
    echo "This step must run in an interactive terminal (Chrome login + 2FA)." >&2
    echo "Open Terminal.app or the Cursor integrated terminal and run:" >&2
    echo "  ./scripts/reseed-chrome-profile.sh" >&2
    echo "Or upload only, then: ./scripts/reseed-chrome-profile.sh --ci-only" >&2
    exit 1
  fi
  if ! command -v gh >/dev/null; then
    echo "Install GitHub CLI (gh) to upload the seed archive." >&2
    exit 1
  fi
  if ! gh auth status >/dev/null 2>&1; then
    echo "GitHub CLI (gh) is not authenticated. Run: gh auth login" >&2
    exit 1
  fi
  if gh release view chrome-profile-seed --repo "$REPO" >/dev/null 2>&1; then
    assets="$(gh release view chrome-profile-seed --repo "$REPO" --json assets --jq '.assets[].name')"
    if grep -Fxq 'chrome-profile.tar.gz' <<<"$assets"; then
      echo "Removing previous unencrypted profile archive from the public release..."
      gh release delete-asset chrome-profile-seed chrome-profile.tar.gz \
        --repo "$REPO" --yes
    fi
  fi
fi

_xquartz_listens_tcp() {
  lsof -iTCP:6000 -sTCP:LISTEN >/dev/null 2>&1
}

_restart_xquartz() {
  echo "Restarting XQuartz so Docker can connect on TCP port 6000..."
  osascript -e 'quit app "XQuartz"' 2>/dev/null || true
  sleep 1
  open -a XQuartz
  for _ in {1..40}; do
    pgrep -qx Xquartz && _xquartz_listens_tcp && return 0
    sleep 0.5
  done
  return 1
}

if [[ "$(uname -s)" == "Darwin" ]]; then
  XHOST="$(command -v xhost 2>/dev/null || true)"
  if [[ -z "$XHOST" && -x /opt/X11/bin/xhost ]]; then
    XHOST=/opt/X11/bin/xhost
    export PATH="/opt/X11/bin:$PATH"
  fi
  if [[ -z "$XHOST" ]]; then
    echo "Install XQuartz first: brew install --cask xquartz" >&2
    echo "Then log out/in and run this script again." >&2
    exit 1
  fi
  if [[ "$(defaults read org.xquartz.X11 nolisten_tcp 2>/dev/null || echo 1)" == "1" ]]; then
    echo "Enabling XQuartz TCP connections for Docker..."
    defaults write org.xquartz.X11 nolisten_tcp -bool false
    _restart_xquartz || true
  elif ! _xquartz_listens_tcp; then
    _restart_xquartz || true
  elif ! pgrep -qx Xquartz; then
    echo "Starting XQuartz..."
    open -a XQuartz
    for _ in {1..40}; do
      pgrep -qx Xquartz && _xquartz_listens_tcp && break
      sleep 0.5
    done
  fi
  if ! pgrep -qx Xquartz; then
    echo "XQuartz did not start. Open it manually: open -a XQuartz" >&2
    exit 1
  fi
  if ! _xquartz_listens_tcp; then
    echo "XQuartz is not listening on TCP port 6000." >&2
    echo "Open XQuartz → Settings → Security → enable \"Allow connections from network clients\"," >&2
    echo "then quit XQuartz and run this script again." >&2
    exit 1
  fi
  export DISPLAY="${DISPLAY:-:0}"
  if ! "$XHOST" +localhost 2>/dev/null; then
    echo "xhost failed (DISPLAY=$DISPLAY). Try in your shell:" >&2
    echo "  open -a XQuartz && export DISPLAY=:0 && /opt/X11/bin/xhost +localhost" >&2
    exit 1
  fi
  # Docker on macOS often needs broader X11 access than +localhost alone.
  "$XHOST" + 2>/dev/null || true
  DISPLAY_ARG="-e DISPLAY=host.docker.internal:0"
else
  DISPLAY_ARG="-e DISPLAY=${DISPLAY:-:0}"
fi

_test_docker_display() {
  echo "Checking Docker → XQuartz display forwarding..."
  if docker run --rm --platform linux/amd64 $DISPLAY_ARG \
    "$PLAYWRIGHT_IMAGE" \
    bash -lc 'apt-get update -qq && apt-get install -y -qq x11-utils >/dev/null && xdpyinfo >/dev/null'; then
    echo "Docker → XQuartz display: OK"
    return 0
  fi
  echo "Docker cannot open the Mac display." >&2
  echo "See scripts/seed-chrome-profile.md → Troubleshooting → Authorization required" >&2
  echo "Quick fix:" >&2
  echo "  open -a XQuartz && sleep 2 && export DISPLAY=:0 && /opt/X11/bin/xhost +localhost && /opt/X11/bin/xhost +" >&2
  return 1
}

if [[ "$(uname -s)" == "Darwin" ]]; then
  _test_docker_display
else
  _test_docker_display || true
fi

if [[ "$PREFLIGHT_ONLY" -eq 1 ]]; then
  echo "Preflight passed."
  exit 0
fi

DOCKER_TTY_FLAGS=(-i -t)

echo "Opening Linux Chrome — complete Airbnb login and 2FA in the browser window."
if [[ "$(uname -m)" == "arm64" ]]; then
  echo "(Apple Silicon: using linux/amd64 container — Playwright Chrome is not available on Linux ARM64.)"
fi
echo

docker run "${DOCKER_TTY_FLAGS[@]}" --rm \
  --platform linux/amd64 \
  $DISPLAY_ARG \
  -e PROFILE_ENCRYPTION_KEY \
  -v "$ROOT:/work" -w /work \
  "$PLAYWRIGHT_IMAGE" \
  bash -lc '
    set -euo pipefail
    apt-get update -qq
    apt-get install -y -qq python3-venv python3-pip >/dev/null
    python3 -m venv /tmp/seed-venv
    /tmp/seed-venv/bin/pip install -q -e .
    /tmp/seed-venv/bin/python /work/scripts/profile_archive.py check-key
    /tmp/seed-venv/bin/playwright install chrome
    /tmp/seed-venv/bin/python -m fetch.main --gui
    archive="$(mktemp /tmp/chrome-profile.XXXXXX.tar.gz)"
    trap '\''rm -f "$archive"'\'' EXIT
    tar czf "$archive" -C /work/profiles calendar-airbnb
    /tmp/seed-venv/bin/python /work/scripts/profile_archive.py \
      encrypt "$archive" /work/chrome-profile.tar.gz.enc
  '

if [[ ! -d profiles/calendar-airbnb ]]; then
  echo "Profile not found at profiles/calendar-airbnb — login may have failed." >&2
  exit 1
fi

echo
echo "Encrypted profile archive:"
test -f "$ARCHIVE"
ls -lh "$ARCHIVE"

if ! command -v gh >/dev/null; then
  echo "Install GitHub CLI (gh) to upload the seed archive." >&2
  exit 1
fi

echo
echo "Uploading to GitHub release chrome-profile-seed..."
if gh release view chrome-profile-seed --repo "$REPO" >/dev/null 2>&1; then
  gh release upload chrome-profile-seed "$ARCHIVE" --repo "$REPO" --clobber
else
  gh release create chrome-profile-seed "$ARCHIVE" \
    --repo "$REPO" \
    --title "Chrome profile seed" \
    --notes "Encrypted temporary archive for seeding the Actions cache."
fi

echo
echo "Local seed uploaded. To finish CI setup:"
echo "  ./scripts/reseed-chrome-profile.sh --ci-only"
echo
echo "Or next time run the full flow in one go:"
echo "  ./scripts/reseed-chrome-profile.sh"
