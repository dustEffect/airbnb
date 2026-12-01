from unittest.mock import MagicMock

import pytest

from fetch import chrome_profile


def _fake_playwright() -> MagicMock:
    return MagicMock()


@pytest.fixture(autouse=True)
def _no_browser_side_effects(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    monkeypatch.setenv("AIRBNB_CHROME_USER_DATA_DIR", str(tmp_path / "profile"))
    monkeypatch.setattr(chrome_profile, "_close_existing_cdp_browser", lambda p: None)
    monkeypatch.setattr(chrome_profile, "_merge_password_prefs", lambda p: None)
    monkeypatch.setattr(chrome_profile, "accept_airbnb_cookies_if_present", lambda p: None)
    monkeypatch.setattr(chrome_profile, "login_airbnb_if_needed", lambda p, root=None: None)
    monkeypatch.setattr(chrome_profile, "_shutdown_context", lambda c: None)


def test_failed_extract_aborts_and_keeps_old_bookings_untouched(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    old = tmp_path / "bookings.json"
    old.write_text('{"bookings": []}')
    monkeypatch.setattr(chrome_profile, "extract_bookings_if_multicalendar", lambda *a, **k: None)

    with pytest.raises(SystemExit, match="Bookings fetch failed"):
        chrome_profile.launch_chrome_profile(
            _fake_playwright(), root=tmp_path, start_url="https://www.airbnb.pt/multicalendar"
        )

    assert old.read_text() == '{"bookings": []}'


def test_successful_extract_does_not_abort(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    monkeypatch.setattr(
        chrome_profile, "extract_bookings_if_multicalendar", lambda *a, **k: tmp_path / "b.json"
    )
    chrome_profile.launch_chrome_profile(
        _fake_playwright(), root=tmp_path, start_url="https://www.airbnb.pt/multicalendar"
    )


def test_non_multicalendar_url_does_not_require_extract(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    called = MagicMock(return_value=None)
    monkeypatch.setattr(chrome_profile, "extract_bookings_if_multicalendar", called)
    chrome_profile.launch_chrome_profile(
        _fake_playwright(), root=tmp_path, start_url="https://www.airbnb.pt/hosting"
    )
    called.assert_not_called()
