from pathlib import Path


def test_seed_cache_key_is_unique_for_each_run_attempt() -> None:
    workflow = Path(".github/workflows/seed-chrome-profile.yml").read_text()

    assert "key: airbnb-chrome-profile-${{ github.run_id }}-${{ github.run_attempt }}" in workflow
