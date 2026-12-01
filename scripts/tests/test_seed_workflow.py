import base64
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import textwrap

import pytest

ROOT = Path(__file__).resolve().parents[2]
SEED = (ROOT / ".github/workflows/seed-chrome-profile.yml").read_text()
PUBLISH = (ROOT / ".github/workflows/publish-calendar.yml").read_text()
PREFIX = "airbnb-chrome-profile-encrypted-v1-"
KEY = base64.b64encode(b"k" * 32).decode()


def step(workflow: str, name: str) -> str:
    return workflow.split(f"      - name: {name}\n", 1)[1].split(
        "\n      - name:", 1
    )[0]


def run_step(workflow: str, name: str, cwd: Path, key: str = KEY) -> subprocess.CompletedProcess:
    script = textwrap.dedent(step(workflow, name).split("        run: |\n", 1)[1])
    env = {
        **os.environ,
        "PATH": f"{Path(sys.executable).parent}{os.pathsep}{os.environ['PATH']}",
        "RUNNER_TEMP": str(cwd),
        "PROFILE_ENCRYPTION_KEY": key,
    }
    return subprocess.run(
        ["bash", "-e", "-o", "pipefail", "-c", script],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
    )


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    (tmp_path / "scripts").symlink_to(ROOT / "scripts", target_is_directory=True)
    (tmp_path / ".venv/bin").mkdir(parents=True)
    (tmp_path / ".venv/bin/python").symlink_to(sys.executable)
    profile = tmp_path / "profiles/calendar-airbnb"
    profile.mkdir(parents=True)
    (profile / "Cookies").write_text("synthetic original session")
    archive = tmp_path / "initial.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        tar.add(profile, arcname="calendar-airbnb")
    env = {**os.environ, "PROFILE_ENCRYPTION_KEY": KEY}
    subprocess.run(
        [sys.executable, str(ROOT / "scripts/profile_archive.py"), "encrypt",
         str(archive), str(tmp_path / "chrome-profile.tar.gz.enc")],
        env=env,
        check=True,
    )
    archive.unlink()
    (profile / "Cookies").unlink()
    profile.rmdir()
    return tmp_path


def test_workflows_cache_only_ciphertext_with_unique_keys() -> None:
    for workflow, name in ((SEED, "Seed Actions cache"), (PUBLISH, "Save encrypted Chrome profile")):
        cache = step(workflow, name)
        assert "path: chrome-profile.tar.gz.enc" in cache
        assert f"key: {PREFIX}${{{{ github.run_id }}}}-${{{{ github.run_attempt }}}}" in cache
    restore = step(PUBLISH, "Restore encrypted Chrome profile")
    assert "path: chrome-profile.tar.gz.enc" in restore
    assert f"            {PREFIX}\n" in restore
    assert "path: profiles/calendar-airbnb" not in SEED + PUBLISH


def test_seed_and_publish_round_trip_updated_session(workspace: Path) -> None:
    assert run_step(SEED, "Validate encrypted Chrome profile archive", workspace).returncode == 0
    assert run_step(PUBLISH, "Decrypt Chrome profile", workspace).returncode == 0
    cookies = workspace / "profiles/calendar-airbnb/Cookies"
    assert cookies.read_text() == "synthetic original session"
    cookies.write_text("synthetic updated session")
    assert run_step(PUBLISH, "Encrypt updated Chrome profile", workspace).returncode == 0
    assert b"synthetic updated session" not in (workspace / "chrome-profile.tar.gz.enc").read_bytes()
    cookies.unlink()
    assert run_step(PUBLISH, "Decrypt Chrome profile", workspace).returncode == 0
    assert cookies.read_text() == "synthetic updated session"
    assert not list(workspace.glob("profile.??????"))


def test_publish_fails_closed_for_missing_or_invalid_archive(workspace: Path) -> None:
    wrong_key = base64.b64encode(b"w" * 32).decode()
    assert run_step(SEED, "Validate encrypted Chrome profile archive", workspace, wrong_key).returncode != 0
    assert run_step(PUBLISH, "Decrypt Chrome profile", workspace, wrong_key).returncode != 0
    assert not (workspace / "profiles/calendar-airbnb").exists()
    (workspace / "chrome-profile.tar.gz.enc").unlink()
    result = run_step(PUBLISH, "Decrypt Chrome profile", workspace)
    assert result.returncode != 0
    assert "Encrypted Chrome profile cache not found" in result.stdout
    assert not list(workspace.glob("profile.??????"))
